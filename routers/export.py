"""
Markdown export — generated on demand from SQLite, never stored. This is
a report, not a second copy of the data: keeping "storage" and "snapshot
for Joplin" as separate concerns means there's never a question of which
one is authoritative.
"""

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse
from datetime import datetime, timezone

from database import get_connection

router = APIRouter(prefix="/api/export", tags=["export"])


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

        return "\n".join(lines)
    finally:
        conn.close()
