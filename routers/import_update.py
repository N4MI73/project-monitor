"""
Import Update — takes a "Project Monitor Update" text block (typed,
pasted, or read client-side from an uploaded .md/.txt file — by the time
it reaches this router, both input methods have already been normalized
to plain text) and updates a single, already-existing project.

Update-only: this never creates a project, and it only ever touches the
project whose Detail panel the import was launched from — the parsed
"Project:" name is checked against that project's actual name and
rejected if they don't match, as a guard against pasting the wrong
project's block in by mistake.

Three-step flow:
1. POST /{project_id}/import/preview  — parses, diffs against current
   values, checks staleness. Writes nothing.
2. POST /{project_id}/import/confirm  — re-parses the SAME text (never
   trusts a client-reconstructed change list), snapshots the fields
   about to change into import_snapshots, then applies the update.
3. POST /{project_id}/import/undo     — restores the most recent
   snapshot for that project and deletes it. One level deep: a new
   import overwrites the previous snapshot, so only the last import can
   ever be undone.

A fourth, read-only endpoint (GET /{project_id}/import/snapshot) lets the
frontend check whether an "Undo Last Import" button should be enabled
without needing to inspect the full project payload for it.
"""

import re
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from database import get_connection, now_iso, VALID_STATUSES, VALID_PRIORITIES

router = APIRouter(prefix="/api/projects", tags=["import"])

UPDATABLE_FIELDS = ["status", "priority", "next_action", "blockers", "notes"]

# Order doesn't strictly matter here since each pattern is anchored and
# distinct, but kept in the same order as the template for readability.
LABEL_PATTERNS = [
    ("project_name", re.compile(r"^project\s*:\s*(.*)$", re.IGNORECASE)),
    ("based_on", re.compile(r"^based on.*?:\s*(.*)$", re.IGNORECASE)),
    ("status", re.compile(r"^status\s*:\s*(.*)$", re.IGNORECASE)),
    ("priority", re.compile(r"^priority\s*:\s*(.*)$", re.IGNORECASE)),
    ("next_action", re.compile(r"^next action\s*:\s*(.*)$", re.IGNORECASE)),
    ("blockers", re.compile(r"^blockers?\s*:\s*(.*)$", re.IGNORECASE)),
    ("notes", re.compile(r"^notes?\s*:\s*(.*)$", re.IGNORECASE)),
]


class ImportText(BaseModel):
    text: str


def parse_update_block(text: str) -> dict:
    """Lenient, line-based parser. Tolerant of a leading '- ' or '* '
    bullet, '**bold**' markers, and extra whitespace. Lines that don't
    match any known label (a '**Project Monitor Update**' header, blank
    lines, stray commentary) are silently ignored rather than raising an
    error — this is meant to survive minor formatting drift, not to be a
    strict grammar.

    Wrapped values (added 2026-12-02): a long Next Action or Notes often
    arrives hard-wrapped onto several lines. A non-bullet, non-blank line
    that directly follows a labeled field is treated as a continuation of
    that field and joined with a single space. A blank line, a new bullet,
    or a code fence ends the field, so commentary after the block (which
    is normally separated by a blank line) is still ignored. Before this
    change, continuation lines were silently dropped and the stored value
    was cut off mid-sentence with no warning."""
    result = {}
    current_field = None
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("```"):
            current_field = None
            continue
        is_bullet = bool(re.match(r"^[-*]\s+", stripped))
        line = re.sub(r"^[-*]\s*", "", stripped)
        line = re.sub(r"^\*\*|\*\*$", "", line).strip()
        if not line:
            current_field = None
            continue

        matched = False
        for field, pattern in LABEL_PATTERNS:
            m = pattern.match(line)
            if m:
                # "**Project:** X" puts the closing bold marker after the
                # colon; strip it so the value isn't stored as "** X".
                result[field] = re.sub(r"^\*\*\s*", "", m.group(1).strip())
                current_field = field
                matched = True
                break
        if matched:
            continue

        if current_field and not is_bullet:
            joined = f"{result[current_field]} {line}".strip()
            result[current_field] = joined
        else:
            # Unknown bullet or stray text outside a field: ignore it and
            # stop any continuation, rather than guessing where it belongs.
            current_field = None

    # Labels present with no value at all are treated as absent, same as
    # before (e.g. a bare "Blockers:" line doesn't clear the field).
    return {k: v for k, v in result.items() if v}


def _diff(parsed: dict, current_row) -> list:
    changes = []
    for field in UPDATABLE_FIELDS:
        if field in parsed:
            new_val = parsed[field].strip()
            old_val = (current_row[field] or "").strip()
            if new_val != old_val:
                changes.append({"field": field, "old": current_row[field] or "", "new": parsed[field]})
    return changes


@router.post("/{project_id}/import/preview")
def preview_import(project_id: int, payload: ImportText):
    conn = get_connection()
    try:
        current = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if current is None:
            raise HTTPException(404, "Project not found")

        parsed = parse_update_block(payload.text)

        if "project_name" not in parsed:
            raise HTTPException(400, "Couldn't find a 'Project:' line in the pasted text.")

        if parsed["project_name"].strip().lower() != current["name"].strip().lower():
            raise HTTPException(
                400,
                f"This text is for '{parsed['project_name']}', but you're importing into "
                f"'{current['name']}'. Open the matching project's Detail panel, or check the "
                f"pasted text.",
            )

        if "status" in parsed and parsed["status"] not in VALID_STATUSES:
            raise HTTPException(400, f"'{parsed['status']}' isn't a valid Status.")
        if "priority" in parsed and parsed["priority"] not in VALID_PRIORITIES:
            raise HTTPException(400, f"'{parsed['priority']}' isn't a valid Priority.")

        changes = _diff(parsed, current)

        based_on = parsed.get("based_on")
        if not based_on:
            stale = True  # unknown provenance — treated cautiously
        else:
            # Both are ISO-8601 strings (based_on is copied verbatim from
            # a prior export's "Last Updated" line), so a plain string
            # comparison is safe and avoids a brittle datetime-parsing
            # dependency on how an AI phrases the timestamp.
            stale = based_on.strip() < (current["updated_at"] or "")

        return {
            "project_id": project_id,
            "project_name": current["name"],
            "based_on": based_on,
            "current_updated_at": current["updated_at"],
            "stale": stale,
            "changes": changes,
        }
    finally:
        conn.close()


@router.post("/{project_id}/import/confirm")
def confirm_import(project_id: int, payload: ImportText):
    conn = get_connection()
    try:
        current = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if current is None:
            raise HTTPException(404, "Project not found")

        # Re-parse and re-diff from the same text rather than trusting a
        # client-reconstructed change list — the pasted/uploaded text is
        # the single source of truth for what this import contains.
        parsed = parse_update_block(payload.text)
        changes = _diff(parsed, current)

        if not changes:
            raise HTTPException(400, "Nothing to import — no fields differ from the current values.")

        snapshot_time = now_iso()
        changed_fields = ",".join(c["field"] for c in changes)
        prior = {c["field"]: c["old"] for c in changes}

        conn.execute(
            """INSERT OR REPLACE INTO import_snapshots
               (project_id, snapshot_time, changed_fields,
                prior_status, prior_priority, prior_next_action, prior_blockers, prior_notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                project_id, snapshot_time, changed_fields,
                prior.get("status"), prior.get("priority"),
                prior.get("next_action"), prior.get("blockers"), prior.get("notes"),
            ),
        )

        updates = {c["field"]: c["new"] for c in changes}
        updates["updated_at"] = now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        conn.execute(f"UPDATE projects SET {set_clause} WHERE id = ?", list(updates.values()) + [project_id])
        conn.commit()

        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@router.post("/{project_id}/import/undo")
def undo_import(project_id: int):
    conn = get_connection()
    try:
        snap = conn.execute(
            "SELECT * FROM import_snapshots WHERE project_id = ?", (project_id,)
        ).fetchone()
        if snap is None:
            raise HTTPException(404, "No import to undo for this project.")

        changed_fields = snap["changed_fields"].split(",")
        restores = {f: snap[f"prior_{f}"] for f in changed_fields}
        restores["updated_at"] = now_iso()

        set_clause = ", ".join(f"{k} = ?" for k in restores)
        conn.execute(f"UPDATE projects SET {set_clause} WHERE id = ?", list(restores.values()) + [project_id])
        conn.execute("DELETE FROM import_snapshots WHERE project_id = ?", (project_id,))
        conn.commit()

        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@router.get("/{project_id}/import/snapshot")
def get_snapshot(project_id: int):
    conn = get_connection()
    try:
        snap = conn.execute(
            "SELECT * FROM import_snapshots WHERE project_id = ?", (project_id,)
        ).fetchone()
        if snap is None:
            return {"exists": False}
        return {"exists": True, "snapshot_time": snap["snapshot_time"], "changed_fields": snap["changed_fields"]}
    finally:
        conn.close()
