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
| Port | 8077 |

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

The database and its four tables (`projects`, `project_relationships`, `knowledge_sources`,
`import_snapshots`) are created automatically on first startup. The real project inventory from
planning is seeded automatically the first time the `projects` table is empty — safe to leave
in place permanently, since it's a no-op on every run after the first.

---

## NAS Deployment (Portainer)

Same update loop as the rest of the self-hosted stack — no local Docker install needed:

1. Push this folder to a GitHub repo (or a folder within `streamdeck-hamradio` or a new repo —
   your call).
2. Portainer → **Stacks** → **Add stack** → **Repository** build method → point at the repo.
3. Deploy. Portainer builds the image from the `Dockerfile` and starts the container per
   `docker-compose.yml`.
4. To ship an update: edit files via GitHub's web interface → commit → Portainer **"Pull and
   redeploy"**. No local build step required.

**Health check:** `http://192.168.6.29:8077/healthz` → `{"status": "ok"}`, for Uptime Kuma /
Portainer to distinguish "container down" from any future data-layer issue. Uptime Kuma monitors
this endpoint, and its status shows as a pill on Personal Portal.

**Persistence:** Project Monitor's entire purpose is the data in `project_monitor.db`, so
`docker-compose.yml` mounts a named Docker volume (`project_monitor_data`) at `/app/data`.
Portainer manages where that volume actually lives on the NAS — you don't need to hardcode a
`/volume2/docker/...` path, and the database survives image rebuilds and redeploys.

**Back it up:** the shared offsite backup (Blog, NAS & Assets project) reads
`project_monitor.db` directly from the `project-monitor_project_monitor_data` volume with SQLite's
online `.backup`, so it works even when the container is down, and sends it to Dropbox, encrypted.
That job picks up any SQLite file in the volume: don't change the database's filename or its
location (`/app/data`) without telling that project.

For a manual copy, click **Backup Database** in the header (or open `/api/backup/db`) to download
`project-monitor-backup-<date>-<time>.db`. Its temporary copy is written to the container's `/tmp`,
never to the volume.
The copy is made with SQLite's online backup API, so it is consistent even if a write lands at the
same moment, and it must pass `PRAGMA integrity_check` before it is sent. The response's
`X-Project-Count` header gives the number of projects in the copy.

**Restore:** stop the container, replace `/app/data/project_monitor.db` in the
`project_monitor_data` volume with the downloaded file (renamed to `project_monitor.db`), then
start the container. A backup copy is a complete database: the app opens it with no conversion.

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
| `GET /api/export/markdown` | Generate a whole-inventory Markdown snapshot, suitable for saving into Joplin |
| `GET /api/export/markdown/{id}` | Same, scoped to a single project — powers the Detail panel's "Export This Project" |
| `POST /api/projects/{id}/import/preview` | Parse a "Project Monitor Update" text block, diff it against the project's current values, check staleness. Writes nothing |
| `POST /api/projects/{id}/import/confirm` | Re-parse the same text, snapshot the fields about to change, apply the update |
| `POST /api/projects/{id}/import/undo` | Restore the most recent import snapshot for a project, then delete it (one level deep) |
| `GET /api/projects/{id}/import/snapshot` | Whether an undo-able snapshot currently exists for a project — powers the Undo button's visibility |
| `GET /api/backup/db` | Download a consistent, integrity-checked copy of the SQLite database (read-only) |
| `GET /api/last-updated` | Returns the hand-maintained `LAST_UPDATED` date shown in the header |
| `GET /healthz` | Health check |

No authentication — LAN-only, matching the rest of the self-hosted app inventory (OmniTools,
IT-Tools, etc.). No credentials of any kind are ever stored in this app; `joplin_link`,
`github_repo`, and `deployment_location` are pointers only, never secrets.

---

## Personal Portal integration

Live — Project Monitor is reachable from Personal Portal's header via a Quick Launch button,
opening `http://192.168.6.29:8077` in a new tab. Same pattern as the existing Portainer/NAS
buttons, not embedded like Bill Day (Personal Portal only runs on the admin computer; Project
Monitor needs to be reachable from both computers). Built and maintained on Personal Portal's
side — no changes needed here.

---

## Import Update

Lets a contributing AI project (typically a Claude project working under its own
`PROJECT_INSTRUCTIONS.md`) hand a status update back to Project Monitor, without reopening the
two-sources-of-truth problem this app exists to prevent. Deliberately narrow:

- **Update-only.** Never creates a project. Matched to the currently open project by exact,
  case-insensitive name — a mismatched name is rejected outright rather than guessed at.
- **Plain text, not JSON.** The input is the same human-readable "Project Monitor Update" block
  a contributing project already produces on request (see `PROJECT_INSTRUCTIONS.md` pattern),
  parsed leniently by `routers/import_update.py::parse_update_block()` — tolerant of minor
  formatting drift (bullet markers, bold markers, extra whitespace), not a strict grammar.
  A value wrapped onto several lines is kept whole: a non-bullet line that directly follows a
  field continues that field, and a blank line, a new bullet or a code fence ends it.
- **File or paste, same code path.** The frontend normalizes an uploaded `.md`/`.txt` file to
  plain text client-side (`File.text()`) before it ever reaches the backend, so there's exactly
  one server-side code path regardless of input method.
- **Preview writes nothing.** `POST /import/preview` parses and diffs but never touches the
  database. `POST /import/confirm` re-parses the *same* text rather than trusting a
  client-reconstructed change list — the pasted/uploaded text is the single source of truth for
  what an import contains, start to finish.
- **Staleness check.** The update block carries an optional "Based on Project Monitor data as
  of" timestamp — expected to be copied verbatim from a prior export's `Last Updated` line.
  Preview compares it against the project's live `updated_at`; older or missing triggers a
  warning (unknown provenance is treated cautiously, not assumed safe), shown in the preview
  before confirming.
- **One-level undo.** Confirm snapshots only the fields it's about to overwrite into
  `import_snapshots` (not a full field set — just `changed_fields`), so Undo can't clobber a
  field this import never touched, even if it's been hand-edited since. A new import replaces
  the previous snapshot outright — only the most recent import can ever be undone.

Dan's working habit: share a project's current Project Monitor export with it *before* asking
for an update, so the resulting block's "Based on" line is always populated rather than
defaulting to the cautious/unknown path.

---

## Archive

`Archived` has always been a valid `status` value — setting it via the existing dropdown (table
row or Detail panel) needs no dedicated UI. What's built on top is purely a filtering behavior:
every filter chip except a dedicated "Archived" one excludes `Archived` projects, as does the
Next Actions view regardless of which table filter is active. Frontend-only (`static/app.js`'s
`applyFilter()` and `renderNextActions()`) — no schema or API change.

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

import_snapshots
├── project_id (PK + FK → projects — one row per project; a new import replaces the old row)
├── snapshot_time, changed_fields (comma-separated list of which fields the last import touched)
└── prior_status, prior_priority, prior_next_action, prior_blockers, prior_notes
    (only the columns named in changed_fields are meaningful for a given row)
```

---

## Current seeded inventory

This is only the first-run seed (`seed_data.py`), used when the `projects` table is empty. The
live inventory is maintained in the app itself.

Personal Portal, ManualShelf, Ham Shack Automation, Propagation Dashboard, HamShackFeed Pro,
N4MI Desktop Instrument Series, ARCCC Field Day Organizer, Blog & NAS Assets, Shack Asset
Manager — 9 projects, one `sibling` relationship (Ham Shack Automation ↔ Desktop Instrument
Series), and knowledge-source entries for most of them. ARCCC Net Control Console and LoTW DXCC
Credit Analyzer (both Lovable-built, cloud-hosted) are intentionally excluded per the planning
decision to track those separately for now.
