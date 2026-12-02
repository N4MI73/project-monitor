const STATUSES = ["Idea", "Planning", "Active", "Paused", "Waiting", "Testing", "Functional", "Operational", "Needs Update", "Archived"];
const PRIORITIES = ["Focus Now", "High", "Normal", "Low", "Someday"];
const PRIORITY_ORDER = { "Focus Now": 0, "High": 1, "Normal": 2, "Low": 3, "Someday": 4 };
const REL_TYPES = ["sub-project", "sibling", "related"];
const STALE_DAYS = 30;

let projects = [];
let currentFilter = "all";
let sortField = "updated_at";
let sortAsc = false;
let lastImportText = "";

const slug = (s) => (s || "").toLowerCase().replace(/\s+/g, "-");

// ---------------------------------------------------------------------
// Data loading
// ---------------------------------------------------------------------

async function loadProjects() {
  const res = await fetch("/api/projects");
  projects = await res.json();
  renderTable();
  renderNextActions();
}

async function loadLastUpdated() {
  try {
    const res = await fetch("/api/last-updated");
    const data = await res.json();
    document.getElementById("version-tag").textContent = `Updated ${fmtDateOnly(data.last_updated)}`;
  } catch (e) { /* non-critical */ }
}

// ---------------------------------------------------------------------
// Filtering / sorting
// ---------------------------------------------------------------------

function isStale(project) {
  const updated = new Date(project.updated_at);
  const days = (Date.now() - updated.getTime()) / (1000 * 60 * 60 * 24);
  return days > STALE_DAYS;
}

function needsAttention(project) {
  return project.status === "Needs Update" || !!project.blockers || isStale(project);
}

function applyFilter(list) {
  // Archived projects are hidden from every other filter — this is the
  // whole point of archiving. The "archived" filter is the one place
  // they're visible, so they can be found and un-archived later.
  if (currentFilter === "archived") {
    return list.filter(p => p.status === "Archived");
  }

  const visible = list.filter(p => p.status !== "Archived");
  switch (currentFilter) {
    case "focus":
      return visible.filter(p => p.priority === "Focus Now" || p.priority === "High");
    case "operational":
      return visible.filter(p => p.status === "Operational" || p.status === "Functional");
    case "needs-attention":
      return visible.filter(needsAttention);
    default:
      return visible;
  }
}

function applySort(list) {
  const copy = [...list];
  copy.sort((a, b) => {
    let av = a[sortField], bv = b[sortField];
    if (sortField === "priority") { av = PRIORITY_ORDER[av] ?? 9; bv = PRIORITY_ORDER[bv] ?? 9; }
    else { av = (av || "").toString().toLowerCase(); bv = (bv || "").toString().toLowerCase(); }
    if (av < bv) return sortAsc ? -1 : 1;
    if (av > bv) return sortAsc ? 1 : -1;
    return 0;
  });
  return copy;
}

// ---------------------------------------------------------------------
// Table rendering
// ---------------------------------------------------------------------

function fmtDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

// For bare "YYYY-MM-DD" strings (no time/offset, like LAST_UPDATED).
// new Date("2026-07-28") parses as UTC midnight, which can display as
// the *previous* day once converted to a timezone behind UTC (e.g.
// Eastern) — constructing from parts instead keeps it in local time
// and avoids that off-by-one.
function fmtDateOnly(dateStr) {
  if (!dateStr) return "—";
  const [y, m, d] = dateStr.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function renderTable() {
  const tbody = document.getElementById("projects-tbody");
  const empty = document.getElementById("table-empty");
  let list = applySort(applyFilter(projects));

  tbody.innerHTML = "";
  empty.hidden = list.length !== 0;

  for (const p of list) {
    const tr = document.createElement("tr");

    tr.innerHTML = `
      <td class="name-cell" data-action="open-detail">${escapeHtml(p.name)}</td>
      <td>${statusSelectHtml(p)}</td>
      <td>${prioritySelectHtml(p)}</td>
      <td class="updated-cell">${fmtDate(p.updated_at)}${needsAttention(p) ? ' <span title="Needs attention" style="color:var(--focus-now)">&#9679;</span>' : ''}</td>
      <td class="editable dim" contenteditable="true" data-field="next_action">${escapeHtml(p.next_action || "")}</td>
      <td class="editable dim" contenteditable="true" data-field="blockers">${escapeHtml(p.blockers || "")}</td>
      <td class="dim">${escapeHtml([p.primary_ai_tool, p.other_ai_tools].filter(Boolean).join(" / "))}</td>
    `;
    tr.dataset.id = p.id;
    tbody.appendChild(tr);
  }

  wireTableRowEvents();
}

function statusSelectHtml(p) {
  const opts = STATUSES.map(s => `<option value="${s}" ${s === p.status ? "selected" : ""}>${s}</option>`).join("");
  return `<select class="status-select s-${slug(p.status)}" data-field="status">${opts}</select>`;
}

function prioritySelectHtml(p) {
  const opts = PRIORITIES.map(pr => `<option value="${pr}" ${pr === p.priority ? "selected" : ""}>${pr}</option>`).join("");
  return `<select class="priority-select p-${slug(p.priority)}" data-field="priority">${opts}</select>`;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function wireTableRowEvents() {
  document.querySelectorAll("#projects-tbody tr").forEach(tr => {
    const id = parseInt(tr.dataset.id, 10);

    tr.querySelector('[data-action="open-detail"]').addEventListener("click", () => openDetail(id));

    tr.querySelectorAll("select[data-field]").forEach(sel => {
      sel.addEventListener("change", async () => {
        await patchProject(id, { [sel.dataset.field]: sel.value });
        sel.className = sel.classList.contains("status-select")
          ? `status-select s-${slug(sel.value)}`
          : `priority-select p-${slug(sel.value)}`;
      });
    });

    tr.querySelectorAll("td.editable[data-field]").forEach(td => {
      td.addEventListener("blur", async () => {
        await patchProject(id, { [td.dataset.field]: td.textContent.trim() });
      });
      td.addEventListener("keydown", (e) => {
        if (e.key === "Enter") { e.preventDefault(); td.blur(); }
      });
    });
  });
}

// ---------------------------------------------------------------------
// Next Actions view
// ---------------------------------------------------------------------

function renderNextActions() {
  const list = document.getElementById("next-actions-list");
  const empty = document.getElementById("next-actions-empty");

  const withActions = projects
    .filter(p => p.status !== "Archived" && p.next_action && p.next_action.trim())
    .sort((a, b) => (PRIORITY_ORDER[a.priority] ?? 9) - (PRIORITY_ORDER[b.priority] ?? 9));

  list.innerHTML = "";
  empty.hidden = withActions.length !== 0;

  for (const p of withActions) {
    const li = document.createElement("li");
    li.innerHTML = `
      <span class="badge badge-${slug(p.status)}">${p.priority}</span>
      <span class="na-project">${escapeHtml(p.name)}</span>
      <span class="na-action">${escapeHtml(p.next_action)}</span>
    `;
    li.querySelector(".na-project").addEventListener("click", () => openDetail(p.id));
    list.appendChild(li);
  }
}

// ---------------------------------------------------------------------
// Project mutation helpers
// ---------------------------------------------------------------------

async function patchProject(id, fields) {
  const res = await fetch(`/api/projects/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(fields),
  });
  if (!res.ok) {
    alert("Update failed — see console for detail.");
    console.error(await res.text());
    return;
  }
  const updated = await res.json();
  const idx = projects.findIndex(p => p.id === id);
  if (idx !== -1) projects[idx] = updated;
  renderNextActions();
  // Re-render the single row's "last updated" without a full table rebuild
  // would be nicer, but a full re-render keeps this simple and correct.
  renderTable();
}

async function createProject() {
  const name = prompt("Project name:");
  if (!name || !name.trim()) return;
  const res = await fetch("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: name.trim() }),
  });
  const created = await res.json();
  projects.unshift(created);
  renderTable();
  renderNextActions();
  openDetail(created.id);
}

async function deleteProject(id) {
  if (!confirm("Delete this project permanently? This cannot be undone.")) return;
  await fetch(`/api/projects/${id}`, { method: "DELETE" });
  projects = projects.filter(p => p.id !== id);
  closeDetail();
  renderTable();
  renderNextActions();
}

// ---------------------------------------------------------------------
// Detail panel
// ---------------------------------------------------------------------

async function openDetail(id) {
  const res = await fetch(`/api/projects/${id}`);
  const p = await res.json();
  renderDetail(p);
  document.getElementById("detail-overlay").hidden = false;
}

function closeDetail() {
  document.getElementById("detail-overlay").hidden = true;
}

function fieldBlock(label, field, value, opts = {}) {
  const isEmpty = !value || !value.toString().trim();
  const display = isEmpty ? (opts.emptyLabel || "—") : escapeHtml(value);
  const cls = isEmpty ? "value editable empty" : "value editable";
  return `
    <div class="detail-field">
      <label>${label}</label>
      <div class="${cls}" contenteditable="true" data-field="${field}">${display}</div>
    </div>
  `;
}

function linkFieldBlock(label, field, value) {
  const isEmpty = !value || !value.toString().trim();
  if (isEmpty) return fieldBlock(label, field, value);
  const looksLikeUrl = /^https?:\/\//i.test(value.trim());
  const display = looksLikeUrl
    ? `<a href="${escapeHtml(value)}" target="_blank" rel="noopener">${escapeHtml(value)}</a>`
    : escapeHtml(value);
  return `
    <div class="detail-field">
      <label>${label}</label>
      <div class="value editable" contenteditable="true" data-field="${field}">${display}</div>
    </div>
  `;
}

function renderDetail(p) {
  const content = document.getElementById("detail-content");

  content.innerHTML = `
    <h2 contenteditable="true" data-field="name">${escapeHtml(p.name)}</h2>

    <div class="detail-export-row">
      <button class="btn-ghost" id="detail-export-btn">Export This Project</button>
      <button class="btn-ghost" id="detail-import-btn">Import Update</button>
      <button class="btn-ghost" id="detail-undo-btn" hidden>Undo Last Import</button>
    </div>

    <div class="import-panel" id="import-panel" hidden>
      <label class="import-panel-label">Upload a Project Monitor Update file</label>
      <input type="file" id="import-file-input" accept=".md,.txt">
      <label class="import-panel-label">...or paste it here</label>
      <textarea id="import-paste-area" rows="6" placeholder="Paste a Project Monitor Update block..."></textarea>
      <div class="import-panel-actions">
        <button class="btn-primary" id="import-preview-btn">Preview Import</button>
        <button class="btn-ghost" id="import-cancel-btn">Cancel</button>
      </div>
      <div class="import-preview" id="import-preview" hidden></div>
    </div>

    <div class="detail-row">
      <div class="detail-field">
        <label>Status</label>
        <select class="status-select s-${slug(p.status)}" id="detail-status" style="width:100%;padding:8px;">
          ${STATUSES.map(s => `<option value="${s}" ${s === p.status ? "selected" : ""}>${s}</option>`).join("")}
        </select>
      </div>
      <div class="detail-field">
        <label>Priority</label>
        <select class="priority-select p-${slug(p.priority)}" id="detail-priority" style="width:100%;padding:8px;">
          ${PRIORITIES.map(pr => `<option value="${pr}" ${pr === p.priority ? "selected" : ""}>${pr}</option>`).join("")}
        </select>
      </div>
    </div>

    ${fieldBlock("Short Description", "short_description", p.short_description)}
    ${fieldBlock("Next Action", "next_action", p.next_action)}
    ${fieldBlock("Blockers", "blockers", p.blockers)}
    ${fieldBlock("Operational Status", "operational_status", p.operational_status)}

    <div class="detail-row">
      ${fieldBlock("Primary AI Tool", "primary_ai_tool", p.primary_ai_tool)}
      ${fieldBlock("Other AI Tools", "other_ai_tools", p.other_ai_tools)}
    </div>

    ${linkFieldBlock("GitHub Repository", "github_repo", p.github_repo)}
    ${fieldBlock("Deployment Location", "deployment_location", p.deployment_location)}
    ${fieldBlock("Joplin Notes", "joplin_link", p.joplin_link)}
    ${fieldBlock("Local Files", "local_files", p.local_files)}
    ${fieldBlock("Local Folders", "local_folders", p.local_folders)}
    ${fieldBlock("Notes / Context", "notes", p.notes)}

    <div class="detail-field">
      <label>Related Projects</label>
      <ul class="rel-list" id="rel-list"></ul>
      <div class="add-row">
        <select id="rel-project-select"></select>
        <select id="rel-type-select">
          ${REL_TYPES.map(t => `<option value="${t}">${t}</option>`).join("")}
        </select>
        <button id="rel-add-btn">Add</button>
      </div>
    </div>

    <div class="detail-field">
      <label>Knowledge Sources</label>
      <ul class="ks-list" id="ks-list"></ul>
      <div class="add-row">
        <input id="ks-source" placeholder="Source (e.g. Claude, Joplin)">
        <input id="ks-type" placeholder="Type (e.g. Development)">
        <input id="ks-purpose" placeholder="Purpose">
        <button id="ks-add-btn">Add</button>
      </div>
    </div>

    <div class="detail-field">
      <label>Last Updated</label>
      <div class="value">${new Date(p.updated_at).toLocaleString()} (set automatically)</div>
    </div>

    <div class="detail-danger">
      <button class="btn-danger" id="delete-project-btn">Delete Project</button>
    </div>
  `;

  wireDetailEvents(p);
}

function wireDetailEvents(p) {
  // Editable text/contenteditable fields, including the title
  document.querySelectorAll("#detail-content [contenteditable][data-field]").forEach(el => {
    el.addEventListener("blur", async () => {
      const val = el.textContent.trim();
      await patchProject(p.id, { [el.dataset.field]: val });
      el.classList.toggle("empty", !val);
    });
    el.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && el.dataset.field !== "notes" && el.dataset.field !== "short_description") {
        e.preventDefault();
        el.blur();
      }
    });
  });

  document.getElementById("detail-status").addEventListener("change", async (e) => {
    await patchProject(p.id, { status: e.target.value });
    e.target.className = `status-select s-${slug(e.target.value)}`;
  });
  document.getElementById("detail-priority").addEventListener("change", async (e) => {
    await patchProject(p.id, { priority: e.target.value });
    e.target.className = `priority-select p-${slug(e.target.value)}`;
  });

  // Relationships
  const relList = document.getElementById("rel-list");
  relList.innerHTML = "";
  (p.relationships || []).forEach(r => {
    const li = document.createElement("li");
    li.innerHTML = `<span><span class="rel-type-tag">${r.relationship_type}</span>${escapeHtml(r.other_project_name)}</span>
                     <button class="rel-remove" title="Remove">&times;</button>`;
    li.querySelector(".rel-remove").addEventListener("click", async () => {
      await fetch(`/api/projects/relationships/${r.id}`, { method: "DELETE" });
      openDetail(p.id);
    });
    relList.appendChild(li);
  });

  const relSelect = document.getElementById("rel-project-select");
  relSelect.innerHTML = projects
    .filter(other => other.id !== p.id)
    .map(other => `<option value="${other.id}">${escapeHtml(other.name)}</option>`)
    .join("");

  document.getElementById("rel-add-btn").addEventListener("click", async () => {
    const otherId = parseInt(relSelect.value, 10);
    const relType = document.getElementById("rel-type-select").value;
    if (!otherId) return;
    await fetch(`/api/projects/${p.id}/relationships`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project_b_id: otherId, relationship_type: relType }),
    });
    openDetail(p.id);
  });

  // Knowledge sources
  const ksList = document.getElementById("ks-list");
  ksList.innerHTML = "";
  (p.knowledge_sources || []).forEach(k => {
    const li = document.createElement("li");
    const parts = [k.source, k.type, k.purpose].filter(Boolean).join(" — ");
    li.innerHTML = `<span>${escapeHtml(parts)}</span><button class="ks-remove" title="Remove">&times;</button>`;
    li.querySelector(".ks-remove").addEventListener("click", async () => {
      await fetch(`/api/projects/knowledge-sources/${k.id}`, { method: "DELETE" });
      openDetail(p.id);
    });
    ksList.appendChild(li);
  });

  document.getElementById("ks-add-btn").addEventListener("click", async () => {
    const source = document.getElementById("ks-source").value.trim();
    const type = document.getElementById("ks-type").value.trim();
    const purpose = document.getElementById("ks-purpose").value.trim();
    if (!source) return;
    await fetch(`/api/projects/${p.id}/knowledge-sources`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source, type: type || null, purpose: purpose || null }),
    });
    openDetail(p.id);
  });

  document.getElementById("delete-project-btn").addEventListener("click", () => deleteProject(p.id));

  document.getElementById("detail-export-btn").addEventListener("click", () => exportProjectMarkdown(p));

  document.getElementById("detail-import-btn").addEventListener("click", () => toggleImportPanel(true));
  document.getElementById("import-cancel-btn").addEventListener("click", () => toggleImportPanel(false));
  document.getElementById("import-preview-btn").addEventListener("click", () => previewImport(p.id));
  document.getElementById("detail-undo-btn").addEventListener("click", () => undoLastImport(p.id));

  refreshUndoButtonState(p.id);
}

// ---------------------------------------------------------------------
// Export
// ---------------------------------------------------------------------

async function exportMarkdown() {
  const res = await fetch("/api/export/markdown");
  const text = await res.text();
  const blob = new Blob([text], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  const date = new Date().toISOString().slice(0, 10);
  a.href = url;
  a.download = `project-monitor-snapshot-${date}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

async function exportProjectMarkdown(p) {
  const res = await fetch(`/api/export/markdown/${p.id}`);
  if (!res.ok) {
    alert("Export failed — see console for detail.");
    console.error(await res.text());
    return;
  }
  const text = await res.text();
  const blob = new Blob([text], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  const date = new Date().toISOString().slice(0, 10);
  a.href = url;
  a.download = `project-monitor-${slug(p.name)}-${date}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

// Database backup (PMN-002): the browser follows the endpoint's own
// Content-Disposition filename, so a plain navigation is enough — no
// need to pull a binary file through fetch() and a Blob.
function backupDatabase() {
  window.location.href = "/api/backup/db";
}

// ---------------------------------------------------------------------
// Import Update
// ---------------------------------------------------------------------

function toggleImportPanel(show) {
  document.getElementById("import-panel").hidden = !show;
  if (!show) {
    document.getElementById("import-preview").hidden = true;
    document.getElementById("import-preview").innerHTML = "";
    document.getElementById("import-file-input").value = "";
    document.getElementById("import-paste-area").value = "";
    lastImportText = "";
  }
}

async function getImportText() {
  const fileInput = document.getElementById("import-file-input");
  const pasteArea = document.getElementById("import-paste-area");
  // A chosen file takes priority over the paste box — if someone fills
  // both by mistake, the file (the more deliberate action) wins.
  if (fileInput.files && fileInput.files[0]) {
    return (await fileInput.files[0].text()).trim();
  }
  return pasteArea.value.trim();
}

const FIELD_LABELS = {
  status: "Status", priority: "Priority", next_action: "Next Action",
  blockers: "Blockers", notes: "Notes",
};

async function previewImport(projectId) {
  const text = await getImportText();
  if (!text) {
    alert("Choose a file or paste an update block first.");
    return;
  }
  lastImportText = text;

  const res = await fetch(`/api/projects/${projectId}/import/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  const data = await res.json();
  if (!res.ok) {
    alert(data.detail || "Preview failed.");
    return;
  }
  renderImportPreview(projectId, data);
}

function renderImportPreview(projectId, data) {
  const el = document.getElementById("import-preview");
  el.hidden = false;

  if (data.changes.length === 0) {
    el.innerHTML = `<p class="import-empty">No differences found — nothing to import.</p>`;
    return;
  }

  const staleWarning = data.stale
    ? `<p class="import-warning">This update's "Based on" timestamp is older than — or missing
       relative to — this project's current Last Updated. Something may have changed here since
       this update was written. Review carefully before confirming.</p>`
    : "";

  const rows = data.changes.map(c => `
    <div class="import-diff-row">
      <div class="import-diff-field">${FIELD_LABELS[c.field] || c.field}</div>
      <div class="import-diff-old">${escapeHtml(c.old || "—")}</div>
      <div class="import-diff-arrow">&rarr;</div>
      <div class="import-diff-new">${escapeHtml(c.new)}</div>
    </div>
  `).join("");

  el.innerHTML = `
    ${staleWarning}
    <div class="import-diff-list">${rows}</div>
    <div class="import-panel-actions">
      <button class="btn-primary" id="import-confirm-btn">Confirm Import</button>
      <button class="btn-ghost" id="import-preview-cancel-btn">Cancel</button>
    </div>
  `;

  document.getElementById("import-confirm-btn").addEventListener("click", () => confirmImport(projectId));
  document.getElementById("import-preview-cancel-btn").addEventListener("click", () => toggleImportPanel(false));
}

async function confirmImport(projectId) {
  const res = await fetch(`/api/projects/${projectId}/import/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: lastImportText }),
  });
  const data = await res.json();
  if (!res.ok) {
    alert(data.detail || "Import failed.");
    return;
  }
  toggleImportPanel(false);
  const idx = projects.findIndex(p => p.id === projectId);
  if (idx !== -1) projects[idx] = data;
  renderTable();
  renderNextActions();
  openDetail(projectId);
}

async function undoLastImport(projectId) {
  if (!confirm("Undo the last import for this project? This restores the fields it changed to their prior values.")) return;
  const res = await fetch(`/api/projects/${projectId}/import/undo`, { method: "POST" });
  const data = await res.json();
  if (!res.ok) {
    alert(data.detail || "Undo failed.");
    return;
  }
  const idx = projects.findIndex(p => p.id === projectId);
  if (idx !== -1) projects[idx] = data;
  renderTable();
  renderNextActions();
  openDetail(projectId);
}

async function refreshUndoButtonState(projectId) {
  const res = await fetch(`/api/projects/${projectId}/import/snapshot`);
  const data = await res.json();
  const btn = document.getElementById("detail-undo-btn");
  if (btn) btn.hidden = !data.exists;
}

// ---------------------------------------------------------------------
// Wiring
// ---------------------------------------------------------------------

document.querySelectorAll(".tab").forEach(tab => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
    tab.classList.add("active");
    document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
    document.getElementById(`view-${tab.dataset.view}`).classList.add("active");
  });
});

document.querySelectorAll(".chip").forEach(chip => {
  chip.addEventListener("click", () => {
    document.querySelectorAll(".chip").forEach(c => c.classList.remove("active"));
    chip.classList.add("active");
    currentFilter = chip.dataset.filter;
    renderTable();
  });
});

document.querySelectorAll("#projects-table thead th[data-sort]").forEach(th => {
  th.addEventListener("click", () => {
    const field = th.dataset.sort;
    if (sortField === field) { sortAsc = !sortAsc; }
    else { sortField = field; sortAsc = true; }
    renderTable();
  });
});

document.getElementById("detail-close").addEventListener("click", closeDetail);
document.getElementById("detail-overlay").addEventListener("click", (e) => {
  if (e.target.id === "detail-overlay") closeDetail();
});
document.getElementById("export-btn").addEventListener("click", exportMarkdown);
document.getElementById("backup-btn").addEventListener("click", backupDatabase);
document.getElementById("new-project-btn").addEventListener("click", createProject);

loadLastUpdated();
loadProjects();
