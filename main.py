"""
Project Monitor — main application entrypoint.

Deployment pattern matches PropMon: Docker on the NAS, deployed via
Portainer's Repository build method. Unlike PropMon (a stateless cache
with nothing to lose on a restart), Project Monitor's whole purpose is
persisted state — see docker-compose.yml for the volume that keeps
project_monitor.db alive across container rebuilds/redeploys.
"""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from database import init_db
from seed_data import seed_if_empty
from routers import projects, export, import_update, backup

# Bumped by hand whenever a meaningful change ships — same manual habit
# as version-bumping before, just shown to Dan as a date instead of a
# semantic version number.
LAST_UPDATED = "2026-12-02"

app = FastAPI(title="Project Monitor", version=LAST_UPDATED)

STATIC_DIR = Path(__file__).resolve().parent / "static"


@app.on_event("startup")
def startup():
    init_db()
    seeded = seed_if_empty()
    if seeded:
        print("Project Monitor: seeded initial project inventory (first run).")


@app.get("/healthz")
def healthz():
    """Matches the PropMon convention — returns ok regardless of data
    state, so Portainer/Uptime Kuma can distinguish 'container down'
    from any future data-layer issue."""
    return {"status": "ok"}


@app.get("/api/last-updated")
def last_updated():
    return {"last_updated": LAST_UPDATED}


app.include_router(projects.router)
app.include_router(export.router)
app.include_router(import_update.router)
app.include_router(backup.router)

# Static files (HTML/CSS/JS) mounted last so it doesn't shadow /api routes.
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def index():
    return FileResponse(str(STATIC_DIR / "index.html"))
