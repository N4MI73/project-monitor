"""
Seed data — the real project inventory gathered during planning, from
Joplin notes, Claude project briefs, and cross-referenced ChatGPT/Gemini
summaries. Runs once, automatically, only if the projects table is empty
(see main.py's startup hook) — safe to leave in place permanently since
it's a no-op on every run after the first.

Next Action fields deliberately mirror each project's Claude "Current
Session Goal" by convention, per the planning decision to avoid
duplicate entry between Project Monitor and the existing Brief.md files.
"""

from database import get_connection, now_iso

PROJECTS = [
    {
        "name": "Personal Portal",
        "short_description": "Locally hosted personal productivity dashboard on the admin computer — weather, calendar, email, tasks, printer, backups, system stats. Includes Bill Day as an embedded sub-module.",
        "status": "Operational",
        "priority": "Normal",
        "next_action": "Hear how Bill Day's reset/history/export flow performs with a full real month of data; fix anything that surfaces.",
        "blockers": None,
        "primary_ai_tool": "Claude",
        "other_ai_tools": None,
        "operational_status": "Operational since 2026-05-27; Bill Day sub-module live since 2026-06-17",
        "joplin_link": "NAS & Self-Hosted: Personal Portal — Architecture & Config, Panel Reference, Technical Gotchas, Session Log",
        "local_files": "C:\\PortalScripts\\server.py",
        "local_folders": "C:\\PortalScripts\\",
        "github_repo": None,
        "deployment_location": "Admin computer, http://127.0.0.1:8074 (localhost aggressively caches in Chrome — always use 127.0.0.1)",
        "notes": "Not on GitHub — holds OAuth tokens. Backed up locally to NAS only. fastapi==0.111.0 / starlette==0.37.2 must stay pinned or Router.__init__ breaks on update.",
    },
    {
        "name": "ManualShelf",
        "short_description": "Locally hosted PDF/document catalog and viewer. Runs as two independent instances (ham computer + admin computer), cross-publishing visibility via a NAS manifest file.",
        "status": "Operational",
        "priority": "Normal",
        "next_action": "Update the supported file types list in the GitHub repo README.",
        "blockers": None,
        "primary_ai_tool": "Claude",
        "other_ai_tools": None,
        "operational_status": "Stable, both instances operational",
        "joplin_link": "Computer Workflows: ManualShelf — Project Summary, Setup & Config",
        "local_files": None,
        "local_folders": "C:\\Ham Scripts\\manualshelf\\ (ham) and C:\\PortalScripts\\manualshelf\\ (admin)",
        "github_repo": None,
        "deployment_location": "Ham computer 127.0.0.1:8075 + Admin computer 127.0.0.1:8075 (independent instances, NAS manifest sync every 5 min)",
        "notes": "Cross-computer visibility is display-only — remote files can't be opened from the other machine. Requires NAS S: drive mapped on both computers.",
    },
    {
        "name": "Ham Shack Automation",
        "short_description": "Stream Deck-driven control layer for the ham shack — mode launchers, rotator control, dashboard/feed launch buttons — spanning both Stream Deck units.",
        "status": "Operational",
        "priority": "Low",
        "next_action": "Add HamShackFeed Pro and ManualShelf launch scripts to the streamdeck-hamradio GitHub repo (currently local-only).",
        "blockers": None,
        "primary_ai_tool": "Claude",
        "other_ai_tools": "Lovable (architecture consult on related ham projects)",
        "operational_status": "Fully configured on both computers",
        "joplin_link": "Ham Radio: Ham Shack — System Reference, Stream Deck — Project Summary & Configuration/Gotchas, Project Backlog",
        "local_files": None,
        "local_folders": "C:\\Ham Scripts\\",
        "github_repo": "https://github.com/N4MI73/streamdeck-hamradio",
        "deployment_location": "Ham computer (control surface) + Admin computer (second Stream Deck)",
        "notes": "Umbrella project — Propagation Dashboard and HamShackFeed Pro are launched from here. Sibling relationship to N4MI Desktop Instrument Series (different toolchain, same repo family). Always use powershell.exe 5.1 for Stream Deck launchers, not pwsh.exe 7.x, except HamShackFeed Pro (installed via MSI).",
    },
    {
        "name": "Propagation Dashboard",
        "short_description": "Real-time HF + 6M propagation dashboard — solar data, band conditions, DX cluster spots, integrated Storm Alert tower-safety system.",
        "status": "Operational",
        "priority": "Low",
        "next_action": "Phase 2: DXCC Most Wanted panel — cross-reference live cluster spots against 66 zero-confirm entities.",
        "blockers": "Most external sites (DXSummit, DXWatch) block iframe embedding — link-only, not embedded.",
        "primary_ai_tool": "Claude",
        "other_ai_tools": None,
        "operational_status": "Stable, single HTML file served by Python, no persistence",
        "joplin_link": "Ham Radio: Propagation Dashboard — Project Summary & Setup, Storm Alert System — Setup & Config",
        "local_files": "C:\\Ham Scripts\\N4MI_PropagationDashboard.html",
        "local_folders": "C:\\Ham Scripts\\",
        "github_repo": "https://github.com/N4MI73/streamdeck-hamradio",
        "deployment_location": "Ham computer, http://127.0.0.1:8073",
        "notes": "Feeds real, tested band-rating logic (rateBand/getTimeOfDay) that PropMon (Desktop Instrument Series) ports from directly — treat this file as the source of truth if the two ever disagree.",
    },
    {
        "name": "HamShackFeed Pro",
        "short_description": "Server-side ham radio content aggregator — RSS from YouTube, blogs, podcasts, and news into one cross-device feed UI.",
        "status": "Operational",
        "priority": "Low",
        "next_action": "Add source name links (click sidebar/favorites source to open its website) — requires a home_url field populated from feed <link> at add time.",
        "blockers": None,
        "primary_ai_tool": "Claude",
        "other_ai_tools": None,
        "operational_status": "Stable; successor to a retired single-HTML-file version",
        "joplin_link": "Ham Radio: HamShackFeed Pro — Project Summary & Setup & Config",
        "local_files": "C:\\Ham Scripts\\hamshackfeed_pro\\server.py",
        "local_folders": "C:\\Ham Scripts\\hamshackfeed_pro\\",
        "github_repo": None,
        "deployment_location": "Ham computer, http://192.168.4.22:8074 (reachable from any LAN device)",
        "notes": "Not yet in the streamdeck-hamradio GitHub repo — flagged as backlog. Port 8074 here is a different machine than Personal Portal's 8074 — no actual conflict, but easy to confuse when troubleshooting.",
    },
    {
        "name": "N4MI Desktop Instrument Series",
        "short_description": "Family of small ESP32-based desktop hardware instruments (LilyGO T-Encoder Pro), starting with a Propagation Monitor. Backend (PropMon) is a small always-on NAS Docker service; firmware is separate.",
        "status": "Active",
        "priority": "Focus Now",
        "next_action": "Begin Track B — ESP32 firmware, Phase 1 (display init + rotary encoder test against mock data). Track A (PropMon backend) is complete and live.",
        "blockers": "3 additional T-Encoder Pro units on order, in transit — needed before the multi-instrument dashboard stand is worth designing.",
        "primary_ai_tool": "Claude",
        "other_ai_tools": None,
        "operational_status": "PropMon backend live and verified; firmware not started",
        "joplin_link": None,
        "local_files": None,
        "local_folders": None,
        "github_repo": "https://github.com/N4MI73/streamdeck-hamradio (propmon/ folder)",
        "deployment_location": "PropMon backend: NAS Docker, http://192.168.6.29:8076 (Portainer Repository build, unless-stopped restart policy)",
        "notes": "Sibling to Ham Shack Automation, not a sub-project — different toolchain (PlatformIO/Arduino C++ vs. Python/PowerShell/Flask). TEMPEST_TOKEN set as a Portainer environment variable, never committed to docker-compose.yml — a token was accidentally committed once and had to be rotated at the source, not just edited out of the file.",
    },
    {
        "name": "ARCCC Field Day Organizer",
        "short_description": "Planning committee tool for organizing ARRL and Winter Field Day — currently in content-design phase (areas, roles, milestones), tool choice deliberately deferred.",
        "status": "Planning",
        "priority": "High",
        "next_action": "Before the January budget vote: complete club equipment inventory (Area 9) and gather historical expenditure figures (Area 11). Also bring the PIO vs. PAO naming question to the committee.",
        "blockers": "Tool decision (shared doc/spreadsheet vs. lightweight app) deliberately deferred until content volume and update-frequency needs are clearer.",
        "primary_ai_tool": "ChatGPT",
        "other_ai_tools": "Claude (document drafting — AAR template, slides, working draft)",
        "operational_status": "Content design substantially advanced; no application built yet",
        "joplin_link": None,
        "local_files": "Field_Day_Organizer_Working_Draft.md, ARCCC_FD2026_AAR_Completed.docx, ARCCC_FD2026_AAR_Slides.pptx",
        "local_folders": None,
        "github_repo": None,
        "deployment_location": None,
        "notes": "Hard requirement once built: must export snapshots to the club's Google Drive. Access level decided: co-directors + area leads + general committee. Stretch goal (not active): possible future integration with a separate club-management system a friend is building.",
    },
    {
        "name": "Blog & NAS Assets",
        "short_description": "n4mi.tech WordPress site maintenance/backups, plus NAS backup automation and shared folder organization between the two computers.",
        "status": "Operational",
        "priority": "Low",
        "next_action": "Routine — monthly WordPress maintenance checklist; no open build item.",
        "blockers": None,
        "primary_ai_tool": "ChatGPT",
        "other_ai_tools": "Claude (backup scripts, NAS troubleshooting)",
        "operational_status": "Operational, automated backups running nightly",
        "joplin_link": "Blog: Monthly WordPress Maintenance Checklist, WordPress Backup Automation",
        "local_files": None,
        "local_folders": "D:\\Documents\\n4mi.tech.assets",
        "github_repo": None,
        "deployment_location": "n4mi.tech hosted via QTH.com; backups to Dropbox (offsite) + NAS (onsite)",
        "notes": "UpdraftPlus occasionally logs a benign 'backup delayed, low traffic' warning — expected behavior, no action needed.",
    },
    {
        "name": "Shack Asset Manager",
        "short_description": "Idea-stage tool to answer 'where is it?' in under 10 seconds for shack/workshop equipment.",
        "status": "Idea",
        "priority": "Someday",
        "next_action": "Begin design after the Workshop Organization Week 4 inventory sprint completes (storage locations labeled, club + portable gear inventoried).",
        "blockers": "Gated behind Workshop Organization physical inventory work, which is not itself tracked here.",
        "primary_ai_tool": None,
        "other_ai_tools": "ChatGPT (original idea capture)",
        "operational_status": None,
        "joplin_link": None,
        "local_files": None,
        "local_folders": None,
        "github_repo": None,
        "deployment_location": None,
        "notes": "Deliberately not started — do not begin design work until the prerequisite inventory sprint is done.",
    },
]

# (project_name_a, project_name_b, relationship_type)
RELATIONSHIPS = [
    ("Ham Shack Automation", "N4MI Desktop Instrument Series", "sibling"),
]

# (project_name, source, type, purpose)
KNOWLEDGE_SOURCES = [
    ("Personal Portal", "Claude", "Development", "Architecture, coding, iterative build"),
    ("Personal Portal", "Joplin", "Documentation", "Session log, panel reference, technical gotchas"),
    ("ManualShelf", "Claude", "Development", "Coding, cross-computer manifest design"),
    ("ManualShelf", "Joplin", "Documentation", "Setup & config reference"),
    ("Ham Shack Automation", "Claude", "Development", "Scripts, Stream Deck configuration"),
    ("Ham Shack Automation", "GitHub", "Source Code", "streamdeck-hamradio repository"),
    ("Propagation Dashboard", "Claude", "Development", "Dashboard build and storm alert logic"),
    ("Propagation Dashboard", "GitHub", "Source Code", "streamdeck-hamradio repository"),
    ("HamShackFeed Pro", "Claude", "Development", "Flask/SQLite rebuild from HTML predecessor"),
    ("N4MI Desktop Instrument Series", "Claude", "Development", "PropMon backend + firmware planning"),
    ("N4MI Desktop Instrument Series", "GitHub", "Source Code", "streamdeck-hamradio/propmon"),
    ("ARCCC Field Day Organizer", "ChatGPT", "Planning", "Content model, area structure, workflow design"),
    ("ARCCC Field Day Organizer", "Claude", "Documentation", "AAR template, completed AAR, presentation slides"),
    ("Blog & NAS Assets", "ChatGPT", "Planning", "WordPress optimization, backup strategy"),
    ("Blog & NAS Assets", "Claude", "Development", "Backup scripts, NAS troubleshooting"),
    ("Shack Asset Manager", "ChatGPT", "Planning", "Original idea capture"),
]


def seed_if_empty() -> bool:
    """Returns True if seeding actually ran, False if data already existed."""
    conn = get_connection()
    try:
        count = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        if count > 0:
            return False

        ts = now_iso()
        name_to_id = {}
        for p in PROJECTS:
            cur = conn.execute(
                """INSERT INTO projects
                   (name, short_description, status, priority, next_action, blockers,
                    primary_ai_tool, other_ai_tools, operational_status, joplin_link,
                    local_files, local_folders, github_repo, deployment_location, notes,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    p["name"], p["short_description"], p["status"], p["priority"],
                    p["next_action"], p["blockers"], p["primary_ai_tool"], p["other_ai_tools"],
                    p["operational_status"], p["joplin_link"], p["local_files"],
                    p["local_folders"], p["github_repo"], p["deployment_location"],
                    p["notes"], ts, ts,
                ),
            )
            name_to_id[p["name"]] = cur.lastrowid

        for a_name, b_name, rel_type in RELATIONSHIPS:
            conn.execute(
                """INSERT OR IGNORE INTO project_relationships
                   (project_a_id, project_b_id, relationship_type) VALUES (?, ?, ?)""",
                (name_to_id[a_name], name_to_id[b_name], rel_type),
            )

        for proj_name, source, ktype, purpose in KNOWLEDGE_SOURCES:
            conn.execute(
                """INSERT INTO knowledge_sources (project_id, source, type, purpose)
                   VALUES (?, ?, ?, ?)""",
                (name_to_id[proj_name], source, ktype, purpose),
            )

        conn.commit()
        return True
    finally:
        conn.close()
