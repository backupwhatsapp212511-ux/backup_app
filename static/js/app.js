/* ASSETRACK — frontend application logic */

const API = "/api";
const CATEGORIES = ["Desktop","Laptop","Server","Monitor","Printer","Networking","Peripheral","Storage","Other"];
const ASSET_STATUSES = ["Active","In Repair","In Storage","Retired","Disposed"];
const WARRANTY_TYPES = ["Manufacturer","Extended","Third-Party","Service Contract"];
const RECORD_STATUSES = ["Scheduled","In Progress","Completed","Overdue","Cancelled"];

let state = {
  view: "dashboard",
  assets: [],
  schedules: [],
  records: [],
  warranties: [],
};

// ---------------- helpers ----------------

function $(sel, root = document) { return root.querySelector(sel); }
function $all(sel, root = document) { return [...root.querySelectorAll(sel)]; }
function statusClass(status) { return "s-" + String(status).toLowerCase().replace(/\s+/g, "-"); }
function fmtMoney(v) { return v == null ? "—" : "$" + Number(v).toLocaleString(undefined, {minimumFractionDigits:2, maximumFractionDigits:2}); }
function fmtDate(v) { if(!v) return "—"; const d = new Date(v + "T00:00:00"); return isNaN(d) ? v : d.toLocaleDateString(undefined,{year:"numeric",month:"short",day:"numeric"}); }
function daysUntil(v){ if(!v) return null; const today = new Date(); today.setHours(0,0,0,0); const d = new Date(v+"T00:00:00"); return Math.round((d-today)/86400000); }

async function api(path, options = {}) {
  const res = await fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

function toast(msg, isError = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast show" + (isError ? " error" : "");
  setTimeout(() => { t.className = "toast"; }, 2600);
}

// ---------------- navigation ----------------

const VIEW_META = {
  dashboard: ["Dashboard", "Fleet overview — status, warranty and maintenance health at a glance"],
  assets: ["Assets", "Search, register, and manage every tracked hardware asset"],
  maintenance: ["Maintenance", "Recurring schedules and completed service history"],
  warranty: ["Warranty", "Coverage records and expiry tracking across the fleet"],
};

function switchView(view) {
  state.view = view;
  $all(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === view));
  $all(".view").forEach(v => v.classList.add("hidden"));
  $(`#view-${view}`).classList.remove("hidden");
  $("#view-title").textContent = VIEW_META[view][0];
  $("#view-subtitle").textContent = VIEW_META[view][1];
  loadView(view);
}

function loadView(view) {
  if (view === "dashboard") loadDashboard();
  if (view === "assets") loadAssets();
  if (view === "maintenance") loadMaintenance();
  if (view === "warranty") loadWarranty();
}

// ---------------- dashboard ----------------

async function loadDashboard() {
  try {
    const stats = await api("/dashboard/stats");
    renderStats(stats);
    renderCategoryBars(stats.by_category, stats.total_assets);
    const alerts = await api("/alerts");
    renderAlerts(alerts);
  } catch (e) { toast(e.message, true); }
}

function renderStats(s) {
  const cards = [
    { label: "Total Assets", value: s.total_assets, accent: "var(--blue)" },
    { label: "Active", value: s.active_assets, accent: "var(--green)" },
    { label: "In Repair", value: s.in_repair, accent: "var(--amber)" },
    { label: "Warranty Expiring (30d)", value: s.warranty_expiring_soon, accent: "var(--amber)" },
    { label: "Maintenance Overdue", value: s.maintenance_overdue, accent: "var(--red)" },
    { label: "Fleet Value", value: fmtMoney(s.total_value), accent: "var(--blue)", small: true },
  ];
  $("#stat-grid").innerHTML = cards.map(c => `
    <div class="stat-card" style="--accent:${c.accent}">
      <span class="stat-label">${c.label}</span>
      <div class="stat-value">${c.small ? `<small></small>${c.value}` : c.value}</div>
    </div>
  `).join("");
}

function renderCategoryBars(byCategory, total) {
  const max = Math.max(...byCategory.map(c => c.count), 1);
  $("#category-bars").innerHTML = byCategory.map(c => `
    <div class="cat-row">
      <span class="cat-name">${c.category}</span>
      <div class="cat-track"><div class="cat-fill" style="width:${(c.count/max*100).toFixed(0)}%"></div></div>
      <span class="cat-count">${c.count}</span>
    </div>
  `).join("") || `<div class="alert-empty">No assets yet</div>`;
}

function renderAlerts(alerts) {
  $("#warranty-alert-count").textContent = alerts.warranty_alerts.length;
  $("#maintenance-alert-count").textContent = alerts.maintenance_alerts.length;

  $("#warranty-alerts").innerHTML = alerts.warranty_alerts.length ? alerts.warranty_alerts.map(a => `
    <div class="alert-item" style="--accent:${a.alert_type === 'Expired' ? 'var(--red)' : 'var(--amber)'}">
      <div class="a-main">
        <div><span class="a-tag">${a.asset_tag}</span> <span class="a-name">${a.name}</span></div>
        <div class="a-detail">${a.provider} · ${a.alert_type === 'Expired' ? 'expired' : 'expires'} ${fmtDate(a.end_date)}</div>
      </div>
      <span class="alert-badge" style="color:${a.alert_type === 'Expired' ? 'var(--red)' : 'var(--amber)'}">${a.alert_type}</span>
    </div>
  `).join("") : `<div class="alert-empty">No warranty alerts — all clear</div>`;

  $("#maintenance-alerts").innerHTML = alerts.maintenance_alerts.length ? alerts.maintenance_alerts.map(a => `
    <div class="alert-item" style="--accent:${a.alert_type === 'Overdue' ? 'var(--red)' : 'var(--amber)'}">
      <div class="a-main">
        <div><span class="a-tag">${a.asset_tag}</span> <span class="a-name">${a.name}</span></div>
        <div class="a-detail">${a.maintenance_type} · due ${fmtDate(a.next_due_date)}</div>
      </div>
      <span class="alert-badge" style="color:${a.alert_type === 'Overdue' ? 'var(--red)' : 'var(--amber)'}">${a.alert_type}</span>
    </div>
  `).join("") : `<div class="alert-empty">Nothing due — schedules on track</div>`;
}

// ---------------- assets ----------------

async function loadAssets() {
  try {
    const q = $("#asset-search").value.trim();
    const category = $("#filter-category").value;
    const status = $("#filter-status").value;
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (category) params.set("category", category);
    if (status) params.set("status", status);
    const assets = await api("/assets?" + params.toString());
    state.assets = assets;
    renderAssetsTable(assets);
  } catch (e) { toast(e.message, true); }
}

function renderAssetsTable(assets) {
  $("#assets-tbody").innerHTML = assets.length ? assets.map(a => `
    <tr data-id="${a.asset_id}">
      <td><span class="asset-tag-chip">${a.asset_tag}</span></td>
      <td><strong>${a.name}</strong><br><span class="mono">${a.manufacturer || ""} ${a.model || ""}</span></td>
      <td>${a.category}</td>
      <td>${a.assigned_to || "<span class='mono'>unassigned</span>"}</td>
      <td>${a.location || "—"}</td>
      <td><span class="status-chip ${statusClass(a.status)}"><span class="status-dot"></span>${a.status}</span></td>
      <td><button class="btn btn-sm btn-ghost view-asset-btn" data-id="${a.asset_id}">View</button></td>
    </tr>
  `).join("") : `<tr><td colspan="7" class="empty-note">No assets match your filters.</td></tr>`;

  $all(".view-asset-btn").forEach(b => b.addEventListener("click", (e) => {
    e.stopPropagation();
    openAssetDetail(b.dataset.id);
  }));
  $all("#assets-tbody tr[data-id]").forEach(row => row.addEventListener("click", () => openAssetDetail(row.dataset.id)));
}

function populateAssetFilters() {
  $("#filter-category").innerHTML = `<option value="">All Categories</option>` + CATEGORIES.map(c => `<option>${c}</option>`).join("");
  $("#filter-status").innerHTML = `<option value="">All Statuses</option>` + ASSET_STATUSES.map(s => `<option>${s}</option>`).join("");
}

// ---------------- maintenance ----------------

async function loadMaintenance() {
  try {
    const [schedules, records] = await Promise.all([api("/maintenance/schedules"), api("/maintenance/records")]);
    state.schedules = schedules;
    state.records = records;
    renderSchedules(schedules);
    renderRecords(records);
  } catch (e) { toast(e.message, true); }
}

function renderSchedules(schedules) {
  $("#schedules-tbody").innerHTML = schedules.length ? schedules.map(s => {
    const days = daysUntil(s.next_due_date);
    const cls = days < 0 ? "s-overdue" : days <= 14 ? "s-duesoon" : "s-scheduled-ok";
    const label = days < 0 ? "Overdue" : days <= 14 ? "Due Soon" : "Scheduled";
    return `
    <tr>
      <td><span class="asset-tag-chip">${s.asset_tag}</span> ${s.asset_name}</td>
      <td>${s.maintenance_type}</td>
      <td class="mono">every ${s.frequency_days}d</td>
      <td>${fmtDate(s.next_due_date)}</td>
      <td>${s.assigned_technician || "—"}</td>
      <td><span class="status-chip ${cls}"><span class="status-dot"></span>${label}</span></td>
    </tr>`;
  }).join("") : `<tr><td colspan="6" class="empty-note">No active maintenance schedules.</td></tr>`;
}

function renderRecords(records) {
  $("#records-tbody").innerHTML = records.length ? records.map(r => `
    <tr>
      <td><span class="asset-tag-chip">${r.asset_tag}</span> ${r.asset_name}</td>
      <td>${r.maintenance_type}</td>
      <td><span class="status-chip ${statusClass(r.status)}"><span class="status-dot"></span>${r.status}</span></td>
      <td>${fmtDate(r.scheduled_date)}</td>
      <td>${fmtDate(r.completed_date)}</td>
      <td>${r.technician || "—"}</td>
      <td>${fmtMoney(r.cost)}</td>
    </tr>
  `).join("") : `<tr><td colspan="7" class="empty-note">No maintenance history yet.</td></tr>`;
}

// ---------------- warranty ----------------

async function loadWarranty() {
  try {
    const warranties = await api("/warranties");
    state.warranties = warranties;
    renderWarrantyTable(warranties);
  } catch (e) { toast(e.message, true); }
}

function renderWarrantyTable(warranties) {
  $("#warranty-tbody").innerHTML = warranties.length ? warranties.map(w => {
    const days = daysUntil(w.end_date);
    const cls = days < 0 ? "s-expired" : days <= 30 ? "s-duesoon" : "s-active";
    const label = days < 0 ? "Expired" : days <= 30 ? "Expiring Soon" : "Active";
    return `
    <tr>
      <td><span class="asset-tag-chip">${w.asset_tag}</span> ${w.asset_name}</td>
      <td>${w.provider}</td>
      <td>${w.warranty_type}</td>
      <td>${fmtDate(w.start_date)}</td>
      <td>${fmtDate(w.end_date)}</td>
      <td><span class="status-chip ${cls}"><span class="status-dot"></span>${label}</span></td>
      <td><button class="btn btn-sm btn-danger" data-id="${w.warranty_id}" onclick="deleteWarranty(${w.warranty_id})">Remove</button></td>
    </tr>`;
  }).join("") : `<tr><td colspan="7" class="empty-note">No warranty records yet.</td></tr>`;
}

async function deleteWarranty(id) {
  if (!confirm("Remove this warranty record?")) return;
  try {
    await api(`/warranties/${id}`, { method: "DELETE" });
    toast("Warranty removed");
    loadWarranty();
    if (state.view === "dashboard") loadDashboard();
  } catch (e) { toast(e.message, true); }
}

// ---------------- modal: register / view asset ----------------

function openModal(title, bodyHtml) {
  $("#modal-title").textContent = title;
  $("#modal-body").innerHTML = bodyHtml;
  $("#modal-backdrop").classList.remove("hidden");
}
function closeModal() { $("#modal-backdrop").classList.add("hidden"); }

function assetFormHtml(asset = {}) {
  const v = (k, d = "") => asset[k] ?? d;
  return `
    <form id="asset-form">
      <div class="form-grid">
        <div class="field"><label>Asset Tag *</label><input name="asset_tag" required value="${v('asset_tag')}" placeholder="AST-1011"></div>
        <div class="field"><label>Category *</label>
          <select name="category" required>${CATEGORIES.map(c => `<option ${v('category')===c?'selected':''}>${c}</option>`).join("")}</select>
        </div>
        <div class="field"><label>Name *</label><input name="name" required value="${v('name')}" placeholder="e.g. Dell Latitude 5440"></div>
        <div class="field"><label>Manufacturer</label><input name="manufacturer" value="${v('manufacturer')}"></div>
        <div class="field"><label>Model</label><input name="model" value="${v('model')}"></div>
        <div class="field"><label>Serial Number</label><input name="serial_number" value="${v('serial_number')}"></div>
        <div class="field"><label>Purchase Date</label><input type="date" name="purchase_date" value="${v('purchase_date')}"></div>
        <div class="field"><label>Purchase Cost</label><input type="number" step="0.01" name="purchase_cost" value="${v('purchase_cost')}"></div>
        <div class="field"><label>Vendor</label><input name="vendor" value="${v('vendor')}"></div>
        <div class="field"><label>Location</label><input name="location" value="${v('location')}"></div>
        <div class="field"><label>Assigned To</label><input name="assigned_to" value="${v('assigned_to')}"></div>
        <div class="field"><label>Department</label><input name="department" value="${v('department')}"></div>
        <div class="field"><label>Status</label>
          <select name="status">${ASSET_STATUSES.map(s => `<option ${v('status','Active')===s?'selected':''}>${s}</option>`).join("")}</select>
        </div>
      </div>
      <div class="field"><label>Notes</label><textarea name="notes">${v('notes')}</textarea></div>
      <div class="form-actions">
        <button type="button" class="btn btn-ghost" id="cancel-asset-form">Cancel</button>
        <button type="submit" class="btn btn-primary">${asset.asset_id ? 'Save Changes' : 'Register Asset'}</button>
      </div>
    </form>
  `;
}

function bindAssetForm(assetId = null) {
  $("#cancel-asset-form").addEventListener("click", closeModal);
  $("#asset-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = Object.fromEntries(fd.entries());
    if (payload.purchase_cost === "") payload.purchase_cost = null;
    try {
      if (assetId) {
        await api(`/assets/${assetId}`, { method: "PUT", body: JSON.stringify(payload) });
        toast("Asset updated");
      } else {
        await api("/assets", { method: "POST", body: JSON.stringify(payload) });
        toast("Asset registered");
      }
      closeModal();
      loadAssets();
      if (state.view === "dashboard") loadDashboard();
    } catch (err) { toast(err.message, true); }
  });
}

function openRegisterAsset() {
  openModal("Register Asset", assetFormHtml());
  bindAssetForm();
}

async function openAssetDetail(id) {
  try {
    const a = await api(`/assets/${id}`);
    const html = `
      <div class="form-actions" style="justify-content:space-between; border:none; padding-top:0; margin-top:0;">
        <span class="asset-tag-chip">${a.asset_tag}</span>
        <div style="display:flex; gap:8px;">
          <button class="btn btn-sm btn-ghost" id="edit-asset-btn">Edit</button>
          <button class="btn btn-sm btn-danger" id="delete-asset-btn">Delete</button>
        </div>
      </div>
      <div class="detail-row"><span>Name</span><span>${a.name}</span></div>
      <div class="detail-row"><span>Category</span><span>${a.category}</span></div>
      <div class="detail-row"><span>Manufacturer / Model</span><span>${a.manufacturer || "—"} ${a.model || ""}</span></div>
      <div class="detail-row"><span>Serial Number</span><span class="mono">${a.serial_number || "—"}</span></div>
      <div class="detail-row"><span>Status</span><span><span class="status-chip ${statusClass(a.status)}"><span class="status-dot"></span>${a.status}</span></span></div>
      <div class="detail-row"><span>Location</span><span>${a.location || "—"}</span></div>
      <div class="detail-row"><span>Assigned To</span><span>${a.assigned_to || "—"} ${a.department ? '· '+a.department : ''}</span></div>
      <div class="detail-row"><span>Purchase</span><span>${fmtDate(a.purchase_date)} · ${fmtMoney(a.purchase_cost)}</span></div>
      ${a.notes ? `<div class="detail-row"><span>Notes</span><span>${a.notes}</span></div>` : ""}

      <div class="detail-section">
        <h3>Configuration</h3>
        ${a.configurations.length ? `<table class="mini-table"><thead><tr><th>Component</th><th>Detail</th><th>Spec</th><th>Qty</th></tr></thead><tbody>
          ${a.configurations.map(c => `<tr><td>${c.component_type}</td><td>${c.component_name}</td><td class="mono">${c.specification||""}</td><td>${c.quantity}</td></tr>`).join("")}
        </tbody></table>` : `<div class="empty-note">No configuration recorded.</div>`}
      </div>

      <div class="detail-section">
        <h3>Warranty</h3>
        ${a.warranties.length ? `<table class="mini-table"><thead><tr><th>Provider</th><th>Type</th><th>Ends</th></tr></thead><tbody>
          ${a.warranties.map(w => `<tr><td>${w.provider}</td><td>${w.warranty_type}</td><td>${fmtDate(w.end_date)}</td></tr>`).join("")}
        </tbody></table>` : `<div class="empty-note">No warranty on file.</div>`}
      </div>

      <div class="detail-section">
        <h3>Maintenance Schedules</h3>
        ${a.maintenance_schedules.length ? `<table class="mini-table"><thead><tr><th>Type</th><th>Next Due</th><th>Every</th></tr></thead><tbody>
          ${a.maintenance_schedules.map(s => `<tr><td>${s.maintenance_type}</td><td>${fmtDate(s.next_due_date)}</td><td>${s.frequency_days}d</td></tr>`).join("")}
        </tbody></table>` : `<div class="empty-note">No schedules set.</div>`}
      </div>

      <div class="detail-section">
        <h3>Maintenance History</h3>
        ${a.maintenance_records.length ? `<table class="mini-table"><thead><tr><th>Type</th><th>Status</th><th>Date</th></tr></thead><tbody>
          ${a.maintenance_records.map(r => `<tr><td>${r.maintenance_type}</td><td>${r.status}</td><td>${fmtDate(r.completed_date || r.scheduled_date)}</td></tr>`).join("")}
        </tbody></table>` : `<div class="empty-note">No maintenance logged.</div>`}
      </div>
    `;
    openModal(a.name, html);
    $("#edit-asset-btn").addEventListener("click", () => {
      openModal("Edit Asset", assetFormHtml(a));
      bindAssetForm(a.asset_id);
    });
    $("#delete-asset-btn").addEventListener("click", async () => {
      if (!confirm(`Delete ${a.asset_tag}? This removes all related warranty and maintenance data.`)) return;
      try {
        await api(`/assets/${a.asset_id}`, { method: "DELETE" });
        toast("Asset deleted");
        closeModal();
        loadAssets();
        loadDashboard();
      } catch (err) { toast(err.message, true); }
    });
  } catch (e) { toast(e.message, true); }
}

// ---------------- modal: warranty / schedule / record forms ----------------

function assetOptionsHtml(selectedId) {
  return state.assets.map(a => `<option value="${a.asset_id}" ${String(a.asset_id)===String(selectedId)?'selected':''}>${a.asset_tag} — ${a.name}</option>`).join("");
}

async function ensureAssetsLoaded() {
  if (!state.assets.length) state.assets = await api("/assets");
}

async function openAddWarranty() {
  await ensureAssetsLoaded();
  openModal("Add Warranty", `
    <form id="warranty-form">
      <div class="form-grid">
        <div class="field"><label>Asset *</label><select name="asset_id" required>${assetOptionsHtml()}</select></div>
        <div class="field"><label>Provider *</label><input name="provider" required></div>
        <div class="field"><label>Type</label><select name="warranty_type">${WARRANTY_TYPES.map(t=>`<option>${t}</option>`).join("")}</select></div>
        <div class="field"><label>Cost</label><input type="number" step="0.01" name="cost"></div>
        <div class="field"><label>Start Date *</label><input type="date" name="start_date" required></div>
        <div class="field"><label>End Date *</label><input type="date" name="end_date" required></div>
        <div class="field"><label>Contact Info</label><input name="contact_info"></div>
      </div>
      <div class="field"><label>Coverage Details</label><textarea name="coverage_details"></textarea></div>
      <div class="form-actions">
        <button type="button" class="btn btn-ghost" id="cancel-warranty-form">Cancel</button>
        <button type="submit" class="btn btn-primary">Add Warranty</button>
      </div>
    </form>
  `);
  $("#cancel-warranty-form").addEventListener("click", closeModal);
  $("#warranty-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    try {
      await api("/warranties", { method: "POST", body: JSON.stringify(payload) });
      toast("Warranty added");
      closeModal();
      loadWarranty();
      if (state.view === "dashboard") loadDashboard();
    } catch (err) { toast(err.message, true); }
  });
}

async function openAddSchedule() {
  await ensureAssetsLoaded();
  openModal("New Maintenance Schedule", `
    <form id="schedule-form">
      <div class="form-grid">
        <div class="field"><label>Asset *</label><select name="asset_id" required>${assetOptionsHtml()}</select></div>
        <div class="field"><label>Maintenance Type *</label><input name="maintenance_type" required placeholder="e.g. Dust Cleaning"></div>
        <div class="field"><label>Frequency (days) *</label><input type="number" name="frequency_days" required value="90"></div>
        <div class="field"><label>Next Due Date *</label><input type="date" name="next_due_date" required></div>
        <div class="field"><label>Technician</label><input name="assigned_technician"></div>
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn-ghost" id="cancel-schedule-form">Cancel</button>
        <button type="submit" class="btn btn-primary">Create Schedule</button>
      </div>
    </form>
  `);
  $("#cancel-schedule-form").addEventListener("click", closeModal);
  $("#schedule-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    try {
      await api("/maintenance/schedules", { method: "POST", body: JSON.stringify(payload) });
      toast("Schedule created");
      closeModal();
      loadMaintenance();
      if (state.view === "dashboard") loadDashboard();
    } catch (err) { toast(err.message, true); }
  });
}

async function openLogMaintenance() {
  await ensureAssetsLoaded();
  openModal("Log Maintenance", `
    <form id="record-form">
      <div class="form-grid">
        <div class="field"><label>Asset *</label><select name="asset_id" required>${assetOptionsHtml()}</select></div>
        <div class="field"><label>Maintenance Type *</label><input name="maintenance_type" required></div>
        <div class="field"><label>Status</label><select name="status">${RECORD_STATUSES.map(s=>`<option ${s==='Completed'?'selected':''}>${s}</option>`).join("")}</select></div>
        <div class="field"><label>Technician</label><input name="technician"></div>
        <div class="field"><label>Scheduled Date</label><input type="date" name="scheduled_date"></div>
        <div class="field"><label>Completed Date</label><input type="date" name="completed_date"></div>
        <div class="field"><label>Cost</label><input type="number" step="0.01" name="cost"></div>
      </div>
      <div class="field"><label>Description</label><textarea name="description"></textarea></div>
      <div class="form-actions">
        <button type="button" class="btn btn-ghost" id="cancel-record-form">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Record</button>
      </div>
    </form>
  `);
  $("#cancel-record-form").addEventListener("click", closeModal);
  $("#record-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(new FormData(e.target).entries());
    try {
      await api("/maintenance/records", { method: "POST", body: JSON.stringify(payload) });
      toast("Maintenance logged");
      closeModal();
      loadMaintenance();
      if (state.view === "dashboard") loadDashboard();
    } catch (err) { toast(err.message, true); }
  });
}

// ---------------- init ----------------

function init() {
  populateAssetFilters();

  $all(".nav-item").forEach(b => b.addEventListener("click", () => switchView(b.dataset.view)));

  $("#btn-add-asset").addEventListener("click", openRegisterAsset);
  $("#btn-add-warranty").addEventListener("click", openAddWarranty);
  $("#btn-add-schedule").addEventListener("click", openAddSchedule);
  $("#btn-log-maintenance").addEventListener("click", openLogMaintenance);

  $("#modal-close").addEventListener("click", closeModal);
  $("#modal-backdrop").addEventListener("click", (e) => { if (e.target.id === "modal-backdrop") closeModal(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

  let searchTimer;
  $("#asset-search").addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(loadAssets, 250); });
  $("#filter-category").addEventListener("change", loadAssets);
  $("#filter-status").addEventListener("change", loadAssets);

  switchView("dashboard");
}

document.addEventListener("DOMContentLoaded", init);
