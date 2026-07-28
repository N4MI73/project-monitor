"""
Markdown export — generated on demand from SQLite, never stored. This is
a report, not a second copy of the data: keeping "storage" and "snapshot
for Joplin" as separate concerns means there's never a question of which
one is authoritative.

Two endpoints:
- /api/export/markdown            — whole-inventory export (unchanged)
- /api/export/markdown/{id}       — single-project export, for the
  Detail panel's "Export This Project" button. Shares the exact same
  per-project formatting as the whole-inventory export via
  _project_to_lines(), so the two can never drift apart from each other
  — a field added to one export shows up in both automatically.
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from datetime import datetime, timezone

from database import get_connection

router = APIRouter(prefix="/api/export", tags=["export"])


def _project_to_lines(p) -> list[str]:
    """Render a single project row as its Markdown block. Shared by both
    the whole-inventory export and the single-project export so the two
    never drift apart from each other."""
    lines = []
    lines.append(f"## {p['name']}")
    lines.append("")
    lines.append(f"- **Status:** {p['status']}")
    lines.append(f"- **Priority:** {p['priority']}")
    lines.append(f"- **Last Updated:** {p['updated_at']}")
    if p["next_action"]:
        lines.append(f"- **Next Action:** {p['next_action']}")
    if p["blockers"]:
        lines.append(f"- **Blockers:** {p['blockers']}")

    tools = [t for t in (p["primary_ai_tool"], p["other_ai_tools"]) if t]
    if tools:
        lines.append(f"- **AI Tools:** {' / '.join(tools)}")
    if p["joplin_link"]:
        lines.append(f"- **Joplin:** {p['joplin_link']}")
    if p["github_repo"]:
        lines.append(f"- **GitHub:** {p['github_repo']}")
    if p["deployment_location"]:
        lines.append(f"- **Deployment:** {p['deployment_location']}")
    if p["short_description"]:
        lines.append("")
        lines.append(p["short_description"])
    if p["notes"]:
        lines.append("")
        lines.append(f"*Notes:* {p['notes']}")
    lines.append("")
    lines.append("---")
    lines.append("")
    return lines


@router.get("/markdown", response_class=PlainTextResponse)
def export_markdown():
    conn = get_connection()
    try:
        projects = conn.execute("SELECT * FROM projects ORDER BY name").fetchall()

        lines = []
        export_date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines.append("# Project Monitor — Snapshot")
        lines.append("")
        lines.append(f"*Exported {export_date}*")
        lines.append("")

        for p in projects:
            lines.extend(_project_to_lines(p))

        return "\n".join(lines)
    finally:
        conn.close()


@router.get("/markdown/{project_id}", response_class=PlainTextResponse)
def export_project_markdown(project_id: int):
    conn = get_connection()
    try:
        p = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if p is None:
            raise HTTPException(404, "Project not found")

        export_date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines = []
        lines.append(f"# Project Monitor — {p['name']}")
        lines.append("")
        lines.append(f"*Exported {export_date}*")
        lines.append("")
        lines.extend(_project_to_lines(p))

        return "\n".join(lines)
    finally:
        conn.close()
