"""
Projects API — CRUD for projects, plus relationships and knowledge
sources. Kept as one router since all three tables exist to serve the
same page (Project Detail) and splitting them into separate files would
just mean jumping between files for one logical feature.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from database import get_connection, now_iso, VALID_STATUSES, VALID_PRIORITIES, VALID_RELATIONSHIP_TYPES

router = APIRouter(prefix="/api/projects", tags=["projects"])


# ---------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------

class ProjectCreate(BaseModel):
    name: str
    short_description: Optional[str] = None
    status: str = "Idea"
    priority: str = "Normal"
    next_action: Optional[str] = None
    blockers: Optional[str] = None
    primary_ai_tool: Optional[str] = None
    other_ai_tools: Optional[str] = None
    operational_status: Optional[str] = None
    joplin_link: Optional[str] = None
    local_files: Optional[str] = None
    local_folders: Optional[str] = None
    github_repo: Optional[str] = None
    deployment_location: Optional[str] = None
    notes: Optional[str] = None


class ProjectUpdate(BaseModel):
    """Every field optional — this is what powers inline single-cell
    editing. A PATCH only needs to send the one field that changed."""
    name: Optional[str] = None
    short_description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    next_action: Optional[str] = None
    blockers: Optional[str] = None
    primary_ai_tool: Optional[str] = None
    other_ai_tools: Optional[str] = None
    operational_status: Optional[str] = None
    joplin_link: Optional[str] = None
    local_files: Optional[str] = None
    local_folders: Optional[str] = None
    github_repo: Optional[str] = None
    deployment_location: Optional[str] = None
    notes: Optional[str] = None


class RelationshipCreate(BaseModel):
    project_b_id: int
    relationship_type: str


class KnowledgeSourceCreate(BaseModel):
    source: str
    type: Optional[str] = None
    purpose: Optional[str] = None


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------

def _row_to_dict(row) -> dict:
    return dict(row)


def _validate_status(status: Optional[str]):
    if status is not None and status not in VALID_STATUSES:
        raise HTTPException(400, f"Invalid status. Must be one of: {', '.join(VALID_STATUSES)}")


def _validate_priority(priority: Optional[str]):
    if priority is not None and priority not in VALID_PRIORITIES:
        raise HTTPException(400, f"Invalid priority. Must be one of: {', '.join(VALID_PRIORITIES)}")


# ---------------------------------------------------------------------
# Project CRUD
# ---------------------------------------------------------------------

@router.get("")
def list_projects():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


@router.get("/{project_id}")
def get_project(project_id: int):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Project not found")
        project = _row_to_dict(row)

        rels = conn.execute(
            """
            SELECT r.id, r.relationship_type, r.project_a_id, r.project_b_id,
                   pa.name AS project_a_name, pb.name AS project_b_name
            FROM project_relationships r
            JOIN projects pa ON pa.id = r.project_a_id
            JOIN projects pb ON pb.id = r.project_b_id
            WHERE r.project_a_id = ? OR r.project_b_id = ?
            """,
            (project_id, project_id),
        ).fetchall()
        # Normalize so the frontend always sees "this project" vs "the other one",
        # regardless of which side of the relationship it was stored on.
        project["relationships"] = [
            {
                "id": r["id"],
                "relationship_type": r["relationship_type"],
                "other_project_id": r["project_b_id"] if r["project_a_id"] == project_id else r["project_a_id"],
                "other_project_name": r["project_b_name"] if r["project_a_id"] == project_id else r["project_a_name"],
            }
            for r in rels
        ]

        sources = conn.execute(
            "SELECT * FROM knowledge_sources WHERE project_id = ? ORDER BY id", (project_id,)
        ).fetchall()
        project["knowledge_sources"] = [_row_to_dict(s) for s in sources]

        return project
    finally:
        conn.close()


@router.post("", status_code=201)
def create_project(payload: ProjectCreate):
    _validate_status(payload.status)
    _validate_priority(payload.priority)
    ts = now_iso()
    conn = get_connection()
    try:
        cur = conn.execute(
            """INSERT INTO projects
               (name, short_description, status, priority, next_action, blockers,
                primary_ai_tool, other_ai_tools, operational_status, joplin_link,
                local_files, local_folders, github_repo, deployment_location, notes,
                created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                payload.name, payload.short_description, payload.status, payload.priority,
                payload.next_action, payload.blockers, payload.primary_ai_tool,
                payload.other_ai_tools, payload.operational_status, payload.joplin_link,
                payload.local_files, payload.local_folders, payload.github_repo,
                payload.deployment_location, payload.notes, ts, ts,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _row_to_dict(row)
    finally:
        conn.close()


@router.patch("/{project_id}")
def update_project(project_id: int, payload: ProjectUpdate):
    _validate_status(payload.status)
    _validate_priority(payload.priority)

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "No fields provided to update")

    conn = get_connection()
    try:
        existing = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
        if existing is None:
            raise HTTPException(404, "Project not found")

        updates["updated_at"] = now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [project_id]
        conn.execute(f"UPDATE projects SET {set_clause} WHERE id = ?", values)
        conn.commit()

        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return _row_to_dict(row)
    finally:
        conn.close()


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: int):
    conn = get_connection()
    try:
        existing = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
        if existing is None:
            raise HTTPException(404, "Project not found")
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------
# Relationships
# ---------------------------------------------------------------------

@router.post("/{project_id}/relationships", status_code=201)
def add_relationship(project_id: int, payload: RelationshipCreate):
    if payload.relationship_type not in VALID_RELATIONSHIP_TYPES:
        raise HTTPException(400, f"Invalid relationship_type. Must be one of: {', '.join(VALID_RELATIONSHIP_TYPES)}")
    if payload.project_b_id == project_id:
        raise HTTPException(400, "A project cannot have a relationship with itself")

    conn = get_connection()
    try:
        for pid in (project_id, payload.project_b_id):
            if conn.execute("SELECT id FROM projects WHERE id = ?", (pid,)).fetchone() is None:
                raise HTTPException(404, f"Project {pid} not found")

        cur = conn.execute(
            """INSERT OR IGNORE INTO project_relationships
               (project_a_id, project_b_id, relationship_type) VALUES (?, ?, ?)""",
            (project_id, payload.project_b_id, payload.relationship_type),
        )
        conn.commit()
        return {"id": cur.lastrowid, "project_a_id": project_id,
                "project_b_id": payload.project_b_id, "relationship_type": payload.relationship_type}
    finally:
        conn.close()


@router.delete("/relationships/{relationship_id}", status_code=204)
def delete_relationship(relationship_id: int):
    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT id FROM project_relationships WHERE id = ?", (relationship_id,)
        ).fetchone()
        if existing is None:
            raise HTTPException(404, "Relationship not found")
        conn.execute("DELETE FROM project_relationships WHERE id = ?", (relationship_id,))
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------
# Knowledge sources
# ---------------------------------------------------------------------

@router.post("/{project_id}/knowledge-sources", status_code=201)
def add_knowledge_source(project_id: int, payload: KnowledgeSourceCreate):
    conn = get_connection()
    try:
        if conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
            raise HTTPException(404, "Project not found")
        cur = conn.execute(
            "INSERT INTO knowledge_sources (project_id, source, type, purpose) VALUES (?, ?, ?, ?)",
            (project_id, payload.source, payload.type, payload.purpose),
        )
        conn.commit()
        return {"id": cur.lastrowid, "project_id": project_id, "source": payload.source,
                "type": payload.type, "purpose": payload.purpose}
    finally:
        conn.close()


@router.delete("/knowledge-sources/{source_id}", status_code=204)
def delete_knowledge_source(source_id: int):
    conn = get_connection()
    try:
        existing = conn.execute("SELECT id FROM knowledge_sources WHERE id = ?", (source_id,)).fetchone()
        if existing is None:
            raise HTTPException(404, "Knowledge source not found")
        conn.execute("DELETE FROM knowledge_sources WHERE id = ?", (source_id,))
        conn.commit()
    finally:
        conn.close()
