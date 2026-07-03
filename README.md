# Project Monitor

Central dashboard for tracking N4MI's AI-assisted software projects — what exists, where it
stands, what's next, and which AI tools were involved. Project-centric, not task-centric: this
answers "what should I work on next?" and "where did I leave off?", nothing more.

Reference deployment pattern: same as **PropMon** (N4MI Desktop Instrument Series backend) —
Docker on the NAS, deployed via Portainer's Repository build method, GitHub-mirrored.

---

## Stack

| Component | Technology |
|---|---|
| Backend | Python 3.12 / FastAPI |
| Storage | SQLite (single file, `data/project_monitor.db`) |
| Frontend | Vanilla HTML/CSS/JS — no build step |
| Port | 8077 (PropMon is 8076; Personal Portal is 8074) |

`fastapi==0.111.0` / `starlette==0.37.2` are pinned in `requirements.txt` as a precaution —
these are the exact versions that had to be pinned on Personal Portal after a newer Starlette
release broke `Router.__init__`. Pinning here up front avoids hitting that surprise a second time.

---

## Local development

```powershell
pip install -r requirements.txt --break-system-packages
python -m uvicorn main:app --reload --port 8077
```

Then open `http://127.0.0.1:8077`.

The database and its three tables (`projects`, `project_relationships`, `knowledge_sources`) are
created automatically on first startup. The real project inventory from planning is seeded
automatically the first time the `projects` table is empty — safe to leave in place permanently,
since it's a no-op on every run after the first.

---

## NAS Deployment (Portainer)

Same update loop as PropMon — no local Docker install needed:

1. Push this folder to a GitHub repo (or a folder within `streamdeck-hamradio` or a new repo —
   your call).
2. Portainer → **Stacks** → **Add stack** → **Repository** build method → point at the repo.
3. Deploy. Portainer builds the image from the `Dockerfile` and starts the container per
   `docker-compose.yml`.
4. To ship an update: edit files via GitHub's web interface → commit → Portainer **"Pull and
   redeploy"**. No local build step, same as PropMon's confirmed-working flow.

**Health check:** `http://192.168.6.29:8077/healthz` → `{"status": "ok"}`, for Uptime Kuma /
Portainer to distinguish "container down" from any future data-layer issue.

**Persistence — the one thing that differs from PropMon:** PropMon is a stateless cache, so it
has nothing to lose on a redeploy. Project Monitor's entire purpose is the data in
`project_monitor.db`, so `docker-compose.yml` mounts a named Docker volume
(`project_monitor_data`) at `/app/data`. Portainer manages where that volume actually lives on
the NAS — you don't need to hardcode a `/volume2/docker/...` path, and the database survives
image rebuilds and redeploys.

**Back it up:** add the `project_monitor_data` volume (or its underlying host path — check via
`docker volume inspect project_monitor_data` from a Portainer console) to whatever NAS backup job
already covers the other Docker volumes.

---

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/projects` | List all projects |
| `GET /api/projects/{id}` | Full detail — includes relationships and knowledge sources |
| `POST /api/projects` | Create a project |
| `PATCH /api/projects/{id}` | Update one or more fields — powers inline editing; only `updated_at` is set automatically |
| `DELETE /api/projects/{id}` | Delete a project (cascades to its relationships and knowledge sources) |
| `POST /api/projects/{id}/relationships` | Link to another project (`sub-project` / `sibling` / `related`) |
| `DELETE /api/projects/relationships/{id}` | Remove a relationship |
| `POST /api/projects/{id}/knowledge-sources` | Add a knowledge source row |
| `DELETE /api/projects/knowledge-sources/{id}` | Remove a knowledge source row |
| `GET /api/export/markdown` | Generate a Markdown snapshot, suitable for saving into Joplin |
| `GET /healthz` | Health check |

No authentication — LAN-only, matching the rest of the self-hosted app inventory (OmniTools,
IT-Tools, etc.). No credentials of any kind are ever stored in this app; `joplin_link`,
`github_repo`, and `deployment_location` are pointers only, never secrets.

---

## Personal Portal integration (not yet wired up)

Planned as a Quick Launch header button on Personal Portal, opening `http://192.168.6.29:8077`
in a new tab — same pattern as the existing Portainer/NAS buttons, not embedded like Bill Day
(Personal Portal only runs on the admin computer; Project Monitor needs to be reachable from
both computers). Add the button and icon to Personal Portal's own project when ready — no changes
needed on this side.

---

## What's deliberately not in Phase 1

Per the phased roadmap: Joplin/GitHub API integration, screenshots, tablet-specific layout,
search/tags, and a dedicated Needs Attention view beyond the filter chip. None of these require
changing the schema below, which is why they're safe to defer.

---

## Schema

```
projects
├── id, name, short_description
├── status (Idea/Planning/Active/Paused/Waiting/Testing/Functional/Operational/Needs Update/Archived)
├── priority (Focus Now/High/Normal/Low/Someday)
├── next_action, blockers, notes
├── primary_ai_tool, other_ai_tools
├── operational_status, joplin_link, local_files, local_folders, github_repo, deployment_location
└── created_at, updated_at (both system-set, never hand-typed)

project_relationships
├── project_a_id, project_b_id (FK → projects)
└── relationship_type (sub-project / sibling / related)

knowledge_sources
├── project_id (FK → projects)
└── source, type, purpose
```

---

## Current seeded inventory

Personal Portal, ManualShelf, Ham Shack Automation, Propagation Dashboard, HamShackFeed Pro,
N4MI Desktop Instrument Series, ARCCC Field Day Organizer, Blog & NAS Assets, Shack Asset
Manager — 9 projects, one `sibling` relationship (Ham Shack Automation ↔ Desktop Instrument
Series), and knowledge-source entries for most of them. ARCCC Net Control Console and LoTW DXCC
Credit Analyzer (both Lovable-built, cloud-hosted) are intentionally excluded per the planning
decision to track those separately for now.
