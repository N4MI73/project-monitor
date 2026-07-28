"""
Project Monitor — database layer.

Why SQLite: single portable file, fits the existing NAS backup pattern
(same Robocopy job that already backs up everything else just needs this
one file added to it), and supports real filter/sort/join queries without
hand-rolling that logic against flat JSON or Markdown files.

Why no ORM: the schema is three small tables and the query patterns are
simple. An ORM would add a dependency and an abstraction layer for very
little benefit at this scale — plain sqlite3 + hand-written SQL is easier
to read, debug, and hand to a future Claude session than an ORM's
generated queries would be.
"""

import sqlite3
from pathlib import Path
from datetime import datetime, timezone

# Resolved relative to this file, not the working directory — this is a
# deliberate lesson carried over from Personal Portal and Bill Day, where
# resolving paths relative to cwd broke under Task Scheduler / Stream
# Deck / Docker launches that don't reliably set the working directory.
DATA_DIR = Path(__file__).resolve().parent / "data"
DB_PATH = DATA_DIR / "project_monitor.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    name                TEXT NOT NULL,
    short_description   TEXT,
    status              TEXT NOT NULL DEFAULT 'Idea',
    priority            TEXT NOT NULL DEFAULT 'Normal',
    next_action         TEXT,
    blockers            TEXT,
    primary_ai_tool     TEXT,
    other_ai_tools      TEXT,
    operational_status  TEXT,
    joplin_link         TEXT,
    local_files         TEXT,
    local_folders       TEXT,
    github_repo         TEXT,
    deployment_location TEXT,
    notes               TEXT,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS project_relationships (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    project_a_id        INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    project_b_id        INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    relationship_type   TEXT NOT NULL CHECK (relationship_type IN ('sub-project', 'sibling', 'related')),
    UNIQUE(project_a_id, project_b_id, relationship_type)
);

CREATE TABLE IF NOT EXISTS knowledge_sources (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id          INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source              TEXT NOT NULL,
    type                TEXT,
    purpose             TEXT
);

CREATE TABLE IF NOT EXISTS import_snapshots (
    project_id          INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
    snapshot_time        TEXT NOT NULL,
    changed_fields        TEXT NOT NULL,
    prior_status          TEXT,
    prior_priority        TEXT,
    prior_next_action     TEXT,
    prior_blockers        TEXT,
    prior_notes           TEXT
);

CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
CREATE INDEX IF NOT EXISTS idx_projects_priority ON projects(priority);
CREATE INDEX IF NOT EXISTS idx_relationships_a ON project_relationships(project_a_id);
CREATE INDEX IF NOT EXISTS idx_relationships_b ON project_relationships(project_b_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_project ON knowledge_sources(project_id);
"""

VALID_STATUSES = [
    "Idea", "Planning", "Active", "Paused", "Waiting",
    "Testing", "Functional", "Operational", "Needs Update", "Archived",
]
VALID_PRIORITIES = ["Focus Now", "High", "Normal", "Low", "Someday"]
VALID_RELATIONSHIP_TYPES = ["sub-project", "sibling", "related"]


def now_iso() -> str:
    """UTC timestamp in ISO 8601. Used for created_at/updated_at — never
    hand-typed, always set here, so 'Last Updated' stays trustworthy
    instead of silently going stale."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_connection() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
