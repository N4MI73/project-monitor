"""
Database backup download — PMN-002, added 2026-12-02.

The SQLite database lives in the named Docker volume project_monitor_data,
which no backup job can reach (every existing backup script copies data
*to* the NAS, never *from* it). Dan chose a manual, in-app download
folded into his existing backup routine over a NAS-level volume job.

GET /api/backup/db returns a consistent copy of project_monitor.db:
- Made with SQLite's online backup API, not a plain file copy, so the
  copy is internally consistent even if a write lands at the same moment.
- Checked with PRAGMA integrity_check before it is sent; a failed check
  returns an error instead of a file that looks fine but isn't.
- Read-only: nothing in the live database changes.

Restore (manual): stop the container, replace /app/data/project_monitor.db
in the volume with the downloaded file (renamed back to
project_monitor.db), start the container.
"""

import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from database import get_connection

router = APIRouter(prefix="/api/backup", tags=["backup"])


def _remove(path: Path) -> None:
    path.unlink(missing_ok=True)


@router.get("/db")
def download_db_backup():
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M")
    tmp = Path(tempfile.mkstemp(suffix=".db")[1])

    src = get_connection()
    dst = sqlite3.connect(tmp)
    try:
        src.backup(dst)
        result = dst.execute("PRAGMA integrity_check").fetchone()[0]
        count = dst.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    finally:
        dst.close()
        src.close()

    if result != "ok":
        _remove(tmp)
        raise HTTPException(500, f"Backup copy failed its integrity check: {result}")

    return FileResponse(
        str(tmp),
        media_type="application/vnd.sqlite3",
        filename=f"project-monitor-backup-{stamp}.db",
        headers={"X-Project-Count": str(count)},
        background=BackgroundTask(_remove, tmp),
    )
