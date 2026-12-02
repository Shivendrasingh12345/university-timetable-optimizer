/**
 * Galgotias University — Interactive Timetable Dashboard Controller
 * Vanilla JavaScript + FastAPI REST Integration (zero hardcoded sample data).
 */

const API_BASE =
  window.location.port === "8000" || window.location.pathname.startsWith("/static")
    ? window.location.origin
    : "http://127.0.0.1:8000";

const ORDERED_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const DAY_LABELS = {
  Mon: "Monday",
  Tue: "Tuesday",
  Wed: "Wednesday",
  Thu: "Thursday",
  Fri: "Friday",
  Sat: "Saturday"
};

const VIEW_META = {
  dashboard: {
    title: "Dashboard Overview",
    subtitle: "Academic Scheduling & Resource Management"
  },
  timetable: {
    title: "Weekly Timetable",
    subtitle: "Interactive Monday–Saturday Schedule & Multi-View Explorer"
  },
  results: {
    title: "Optimization Results",
    subtitle: "Greedy Baseline vs Multi-Objective Genetic Algorithm Metrics"
  },
  dataset: {
    title: "Dataset & Validation",
    subtitle: "Manage University Datasets & Validate Custom CSV Uploads"
  }
};

const STATE = {
  activeView: "dashboard",
  viewMode: "overall", // "overall" | "faculty" | "room" | "cohort"
  activeDatasetName: "default",
  dataset: null,
  dashboardStats: null,
  filteredEntries: [],
  entryById: new Map(),
  activeAlgorithm: null,
  activeMetrics: null,
  activeViolations: [],
  lastGreedyResult: null,
  lastGaResult: null,
  comparisonSummary: null,
  activeDatasetSubtab: "courses",
  lastFailedAction: null,
  filters: {
    faculty: "ALL",
    room: "ALL",
    course: "ALL",
    cohort: "ALL",
    day: "ALL"
  },
  gaParams: {
    population_size: 50,
    generations: 100,
    mutation_rate: 0.05,
    crossover_rate: 0.80,
    seed: 42
  }
};

document.addEventListener("DOMContentLoaded", () => {
  initUI();
  loadInitialData();
});

// ---------------------------------------------------------------------------
// Initialization & Navigation
// ---------------------------------------------------------------------------

function initUI() {
  // Sidebar primary navigation
  document.querySelectorAll(".sidebar-link").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchView(btn.dataset.view);
      closeMobileSidebar();
    });
  });

  // Sidebar quick timetable view shortcuts
  document.querySelectorAll(".sidebar-sublink").forEach((btn) => {
    btn.addEventListener("click", () => {
      setViewMode(btn.dataset.quickMode);
      switchView("timetable");
      closeMobileSidebar();
    });
  });

  document.getElementById("brandHomeLink")?.addEventListener("click", (e) => {
    e.preventDefault();
    switchView("dashboard");
    closeMobileSidebar();
  });

  // Mobile sidebar drawer
  document.getElementById("openSidebarBtn")?.addEventListener("click", openMobileSidebar);
  document.getElementById("closeSidebarBtn")?.addEventListener("click", closeMobileSidebar);
  document.getElementById("sidebarBackdrop")?.addEventListener("click", closeMobileSidebar);

  // Alert banner controls
  document.getElementById("dismissAlertBtn")?.addEventListener("click", hideAlertBanner);
  document.getElementById("retryApiBtn")?.addEventListener("click", () => {
    if (typeof STATE.lastFailedAction === "function") {
      STATE.lastFailedAction();
    }
  });

  // Dataset selectors
  document.getElementById("topbarDatasetSelect")?.addEventListener("change", (e) => {
    switchDataset(e.target.value);
  });
  document.getElementById("datasetPageSelect")?.addEventListener("change", (e) => {
    switchDataset(e.target.value);
  });

  // Schedule action buttons (Topbar & Dashboard)
  document.getElementById("topRunGreedyBtn")?.addEventListener("click", () => runGreedyBaseline());
  document.getElementById("topRunGaBtn")?.addEventListener("click", () => runGeneticOptimizer());
  document.getElementById("dashRunGreedyBtn")?.addEventListener("click", () => runGreedyBaseline({ goToTimetable: true }));
  document.getElementById("dashRunGaBtn")?.addEventListener("click", () => runGeneticOptimizer({ goToTimetable: true }));
  document.getElementById("dashOpenTimetableBtn")?.addEventListener("click", () => switchView("timetable"));

  // Timetable View Mode buttons
  document.querySelectorAll(".mode-tab").forEach((btn) => {
    btn.addEventListener("click", () => setViewMode(btn.dataset.mode));
  });

  // 5 Dynamic Filters
  document.getElementById("facultyFilter")?.addEventListener("change", (e) => {
    STATE.filters.faculty = e.target.value;
    fetchFilteredTimetable();
  });
  document.getElementById("roomFilter")?.addEventListener("change", (e) => {
    STATE.filters.room = e.target.value;
    fetchFilteredTimetable();
  });
  document.getElementById("courseFilter")?.addEventListener("change", (e) => {
    STATE.filters.course = e.target.value;
    fetchFilteredTimetable();
  });
  document.getElementById("cohortFilter")?.addEventListener("change", (e) => {
    STATE.filters.cohort = e.target.value;
    fetchFilteredTimetable();
  });
  document.getElementById("dayFilter")?.addEventListener("change", (e) => {
    STATE.filters.day = e.target.value;
    fetchFilteredTimetable();
  });
  document.getElementById("clearFiltersBtn")?.addEventListener("click", clearFilters);

  // Export PDF & CSV buttons
  document.getElementById("exportPdfBtn")?.addEventListener("click", exportFilteredPdf);
  document.getElementById("exportCsvBtn")?.addEventListener("click", exportFilteredCsv);

  // Class Details Modal close handlers
  document.getElementById("closeDetailModalBtn")?.addEventListener("click", closeDetailModal);
  document.getElementById("closeDetailModalFooterBtn")?.addEventListener("click", closeDetailModal);
  document.getElementById("classDetailModal")?.addEventListener("click", (e) => {
    if (e.target.id === "classDetailModal") closeDetailModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeDetailModal();
      closeMobileSidebar();
    }
  });

  // Optimization Results & GA Settings
  document.getElementById("runCompareBtn")?.addEventListener("click", runComparison);
  document.getElementById("toggleGaSettingsBtn")?.addEventListener("click", () => {
    document.getElementById("gaSettingsPanel")?.classList.toggle("hidden");
  });
  document.getElementById("applyGaRunBtn")?.addEventListener("click", () => runGeneticOptimizer());

  bindSlider("popSizeInput", "popSizeVal", (v) => (STATE.gaParams.population_size = parseInt(v, 10)));
  bindSlider("gensInput", "gensVal", (v) => (STATE.gaParams.generations = parseInt(v, 10)));
  bindSlider("mutRateInput", "mutRateVal", (v) => (STATE.gaParams.mutation_rate = parseFloat(v)));
  bindSlider("crossRateInput", "crossRateVal", (v) => (STATE.gaParams.crossover_rate = parseFloat(v)));

  const seedInput = document.getElementById("seedInput");
  if (seedInput) {
    seedInput.addEventListener("input", () => {
      const val = seedInput.value.trim();
      STATE.gaParams.seed = val === "" ? null : parseInt(val, 10);
    });
  }

  // Dataset CSV Upload & Sub-tabs
  document.getElementById("datasetUploadForm")?.addEventListener("submit", handleDatasetUpload);
  document.querySelectorAll(".subtab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".subtab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      STATE.activeDatasetSubtab = btn.dataset.sub;
      renderDatasetTable(btn.dataset.sub);
    });
  });
}

function openMobileSidebar() {
  document.getElementById("appSidebar")?.classList.add("is-open");
  document.getElementById("sidebarBackdrop")?.classList.remove("hidden");
}

function closeMobileSidebar() {
  document.getElementById("appSidebar")?.classList.remove("is-open");
  document.getElementById("sidebarBackdrop")?.classList.add("hidden");
}

function switchView(viewName) {
  if (!VIEW_META[viewName]) return;
  STATE.activeView = viewName;

  document.querySelectorAll(".sidebar-link").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  document.querySelectorAll(".page-view").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `view-${viewName}`);
  });

  setText("topbarTitle", VIEW_META[viewName].title);
  setText("topbarSubtitle", VIEW_META[viewName].subtitle);

  if (viewName === "results") {
    renderComparisonSection();
    renderCharts();
  }
  window.scrollTo({ top: 0, behavior: "instant" });
}

function setViewMode(mode) {
  STATE.viewMode = mode;
  document.querySelectorAll(".mode-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === mode);
  });
  renderTimetableView();
}

function setApiStatus(online) {
  const dot = document.getElementById("apiStatusDot");
  const label = document.getElementById("apiStatusLabel");
  if (dot) {
    dot.classList.toggle("is-online", online);
    dot.classList.toggle("is-offline", !online);
  }
  if (label) {
    label.textContent = online ? "Backend API Connected" : "Backend Offline";
  }
}

function showLoading(message = "Loading...") {
  const overlay = document.getElementById("loadingOverlay");
  const text = document.getElementById("loadingText");
  if (overlay && text) {
    text.textContent = message;
    overlay.classList.add("active");
  }
}

function hideLoading() {
  document.getElementById("loadingOverlay")?.classList.remove("active");
}

function showAlertBanner(message, { isInfo = false, retryFn = null } = {}) {
  const banner = document.getElementById("apiAlertBanner");
  const text = document.getElementById("apiAlertText");
  const retryBtn = document.getElementById("retryApiBtn");
  STATE.lastFailedAction = retryFn;
  if (banner && text) {
    text.textContent = message;
    banner.classList.toggle("is-info", isInfo);
    banner.classList.remove("hidden");
  }
  if (retryBtn) {
    retryBtn.classList.toggle("hidden", !retryFn);
  }
}

function hideAlertBanner() {
  STATE.lastFailedAction = null;
  document.getElementById("apiAlertBanner")?.classList.add("hidden");
}

function bindSlider(inputId, valId, onChange) {
  const input = document.getElementById(inputId);
  const valEl = document.getElementById(valId);
  if (input && valEl) {
    input.addEventListener("input", (e) => {
      valEl.textContent = e.target.value;
      onChange(e.target.value);
    });
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// ---------------------------------------------------------------------------
// API Helpers & Data Loading
// ---------------------------------------------------------------------------

async function apiFetchJson(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  let payload = null;
  try {
    payload = await res.json();
  } catch {
    throw new Error(`Invalid JSON response from server (HTTP ${res.status}).`);
  }
  if (!res.ok) {
    const detail = payload?.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : detail?.message || `Request failed with HTTP ${res.status}`;
    const err = new Error(msg);
    err.errors = detail?.errors || null;
    err.status = res.status;
    throw err;
  }
  return payload;
}

async function loadInitialData() {
  showLoading("Loading university timetable dashboard...");
  try {
    const data = await apiFetchJson("/api/data");
    applyLoadedDataset(data);
    setApiStatus(true);
    hideAlertBanner();

    // Generate initial Greedy schedule on startup so Dashboard KPIs & Timetable show real data
    await runGreedyBaseline({ silent: true });
  } catch (err) {
    console.error("Initial load error:", err);
    setApiStatus(false);
    showAlertBanner(
      `Unable to reach FastAPI backend (${err.message}). Ensure uvicorn is running on 127.0.0.1:8000.`,
      { retryFn: loadInitialData }
    );
  } finally {
    hideLoading();
  }
}

async function refreshDashboardStats() {
  try {
    const stats = await apiFetchJson(
      `/api/dashboard/stats?dataset=${encodeURIComponent(STATE.activeDatasetName)}`
    );
    STATE.dashboardStats = stats;
    renderDashboardStats(stats);
  } catch (err) {
    console.error("Dashboard stats error:", err);
    showAlertBanner(`Failed to refresh dashboard statistics: ${err.message}`, {
      retryFn: refreshDashboardStats
    });
  }
}

function buildFilterQueryParams(includeViewMode = false) {
  const params = new URLSearchParams();
  if (STATE.filters.faculty !== "ALL") params.set("faculty_id", STATE.filters.faculty);
  if (STATE.filters.room !== "ALL") params.set("room_id", STATE.filters.room);
  if (STATE.filters.course !== "ALL") params.set("course_id", STATE.filters.course);
  if (STATE.filters.cohort !== "ALL") params.set("cohort_id", STATE.filters.cohort);
  if (STATE.filters.day !== "ALL") params.set("day", STATE.filters.day);
  if (includeViewMode) params.set("view_mode", STATE.viewMode);
  return params.toString();
}

async function fetchFilteredTimetable() {
  try {
    const qs = buildFilterQueryParams(false);
    const url = qs ? `/api/timetable?${qs}` : "/api/timetable";
    const data = await apiFetchJson(url);

    STATE.filteredEntries = Array.isArray(data.entries) ? data.entries : [];
    STATE.entryById = new Map(STATE.filteredEntries.map((e) => [e.assignment_id, e]));
    hideAlertBanner();
    renderTimetableView();
  } catch (err) {
    console.error("Timetable filter error:", err);
    showAlertBanner(`Could not load timetable: ${err.message}`, {
      retryFn: fetchFilteredTimetable
    });
  }
}

async function switchDataset(datasetName) {
  showLoading(`Switching to ${datasetName} dataset...`);
  try {
    const payload = await apiFetchJson("/api/datasets/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dataset_name: datasetName })
    });
    STATE.lastGreedyResult = null;
    STATE.lastGaResult = null;
    STATE.comparisonSummary = null;

    applyLoadedDataset(payload);
    hideAlertBanner();
    await runGreedyBaseline({ silent: true });
  } catch (err) {
    console.error("Dataset switch error:", err);
    showAlertBanner(err.message, { retryFn: () => switchDataset(datasetName) });
    syncDatasetSelects(STATE.activeDatasetName);
  } finally {
    hideLoading();
  }
}

async function handleDatasetUpload(e) {
  e.preventDefault();
  const feedback = document.getElementById("uploadValidationFeedback");
  const formData = new FormData(e.target);

  showLoading("Validating and loading custom CSV files...");
  try {
    const payload = await apiFetchJson("/api/datasets/upload", {
      method: "POST",
      body: formData
    });

    if (feedback) {
      feedback.className = "upload-feedback is-ok";
      feedback.textContent = `Dataset validated and loaded (${payload.courses_count} courses, ${payload.total_required_sessions} weekly sessions).`;
    }

    ensureCustomOptionExists();
    STATE.lastGreedyResult = null;
    STATE.lastGaResult = null;
    STATE.comparisonSummary = null;

    applyLoadedDataset(payload);
    await runGreedyBaseline({ silent: true });
  } catch (err) {
    if (feedback) {
      feedback.className = "upload-feedback is-error";
      const errs = err.errors || [err.message];
      feedback.innerHTML = `<strong>Validation failed:</strong><br>${errs.map(escapeHtml).join("<br>")}`;
    }
  } finally {
    hideLoading();
  }
}

async function runGreedyBaseline({ goToTimetable = false, silent = false } = {}) {
  if (!silent) showLoading("Generating timetable using Greedy Algorithm...");
  try {
    const data = await apiFetchJson("/api/schedule/baseline", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sort_strategy: "degree",
        dataset_name: STATE.activeDatasetName
      })
    });
    STATE.lastGreedyResult = data;
    await applyScheduleResult(data);
    hideAlertBanner();
    if (goToTimetable) switchView("timetable");
  } catch (err) {
    console.error("Greedy error:", err);
    showAlertBanner(`Greedy scheduling failed: ${err.message}`, {
      retryFn: () => runGreedyBaseline({ goToTimetable })
    });
  } finally {
    if (!silent) hideLoading();
  }
}

async function runGeneticOptimizer({ goToTimetable = false } = {}) {
  showLoading("Optimizing timetable using Genetic Algorithm...");
  try {
    const body = { ...STATE.gaParams, dataset_name: STATE.activeDatasetName };
    const data = await apiFetchJson("/api/schedule/genetic", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    STATE.lastGaResult = data;
    await applyScheduleResult(data);
    hideAlertBanner();
    if (goToTimetable) switchView("timetable");
  } catch (err) {
    console.error("GA error:", err);
    showAlertBanner(`Genetic Algorithm optimization failed: ${err.message}`, {
      retryFn: () => runGeneticOptimizer({ goToTimetable })
    });
  } finally {
    hideLoading();
  }
}

async function runComparison() {
  showLoading("Comparing Greedy vs Genetic Algorithm...");
  try {
    const body = { ...STATE.gaParams, dataset_name: STATE.activeDatasetName };
    const data = await apiFetchJson("/api/schedule/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    STATE.lastGreedyResult = data.baseline;
    STATE.lastGaResult = data.genetic;
    STATE.comparisonSummary = data.summary || null;

    await applyScheduleResult(data.genetic);
    renderComparisonSection();
    renderCharts();
    hideAlertBanner();
  } catch (err) {
    console.error("Comparison error:", err);
    showAlertBanner(`Comparison failed: ${err.message}`, { retryFn: runComparison });
  } finally {
    hideLoading();
  }
}

async function applyScheduleResult(data) {
  STATE.activeAlgorithm = data.algorithm;
  STATE.activeMetrics = data.metrics;
  STATE.activeViolations = data.violations || [];

  await Promise.all([refreshDashboardStats(), fetchFilteredTimetable()]);
  renderResultsMetrics();
  renderComparisonSection();
  renderCharts();
}

// ---------------------------------------------------------------------------
// Filtered PDF & CSV Exports
// ---------------------------------------------------------------------------

async function exportFilteredCsv() {
  const qs = buildFilterQueryParams(false);
  const url = qs ? `${API_BASE}/api/export/csv?${qs}` : `${API_BASE}/api/export/csv`;
  await downloadExportFile(url, `galgotias_timetable_${STATE.activeDatasetName}.csv`, "Exporting CSV...");
}

async function exportFilteredPdf() {
  const qs = buildFilterQueryParams(true);
  const url = `${API_BASE}/api/export/pdf?${qs}`;
  await downloadExportFile(url, `galgotias_timetable_${STATE.activeDatasetName}.pdf`, "Generating printable PDF...");
}

async function downloadExportFile(url, fallbackFilename, loadingMsg) {
  showLoading(loadingMsg);
  try {
    const res = await fetch(url);
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const errJson = await res.json();
        detail = errJson?.detail || detail;
      } catch {
        // ignore non-json
      }
      throw new Error(detail);
    }

    const blob = await res.blob();
    const disposition = res.headers.get("Content-Disposition") || "";
    const match = disposition.match(/filename=([^;]+)/i);
    const filename = match ? match[1].replace(/["']/g, "").trim() : fallbackFilename;

    const blobUrl = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = blobUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(blobUrl);
    hideAlertBanner();
  } catch (err) {
    console.error("Export failed:", err);
    showAlertBanner(`Export failed: ${err.message}`);
  } finally {
    hideLoading();
  }
}

// ---------------------------------------------------------------------------
// Dashboard Overview Rendering
// ---------------------------------------------------------------------------

function renderDashboardStats(stats) {
  if (!stats) return;
  setText("kpiTotalCourses", stats.total_courses);
  setText("kpiTotalFaculty", stats.total_faculty);
  setText("kpiTotalRooms", stats.total_classrooms);
  setText("kpiRequiredSessions", stats.total_required_sessions);
  setText("kpiScheduledClasses", stats.total_scheduled_classes);
  setText("kpiRequiredHint", `Placed into weekly slots`);
  setText("kpiUnscheduledClasses", stats.unscheduled_classes);
  setText("kpiConflicts", stats.scheduling_conflicts);
  setText("kpiRoomUtil", `${stats.room_utilization_pct}%`);
  setText("kpiFacultyWorkloadHint", `Faculty workload: ${stats.faculty_workload_pct}%`);

  const conflictEl = document.getElementById("kpiConflicts");
  if (conflictEl) {
    conflictEl.style.color =
      stats.scheduling_conflicts === 0 ? "var(--success-text)" : "var(--danger-text)";
  }

  const unschedEl = document.getElementById("kpiUnscheduledClasses");
  if (unschedEl) {
    unschedEl.style.color =
      stats.unscheduled_classes === 0 ? "var(--success-text)" : "var(--warning-text)";
  }

  setText("dashDatasetLabel", formatDatasetLabel(stats.dataset_name));
  setText("dashAlgoLabel", stats.algorithm || "Not generated yet");
  setText("dashFitnessLabel", stats.fitness_score !== null ? `${stats.fitness_score} / 1000` : "--");
  setText(
    "dashRuntimeLabel",
    stats.execution_time_ms !== null ? `${stats.execution_time_ms.toFixed(1)} ms` : "--"
  );

  const badge = document.getElementById("dashScheduleBadge");
  if (badge) {
    if (!stats.has_schedule) {
      badge.className = "status-badge is-warning";
      badge.textContent = "Pending";
    } else if (stats.scheduling_conflicts === 0) {
      badge.className = "status-badge is-success";
      badge.textContent = "Conflict-Free";
    } else {
      badge.className = "status-badge is-danger";
      badge.textContent = `${stats.scheduling_conflicts} Conflict(s)`;
    }
  }
}

// ---------------------------------------------------------------------------
// Interactive Weekly Timetable Rendering (Mon–Sat, 4 Modes, Modal)
// ---------------------------------------------------------------------------

function populateFilterSelects(data) {
  const facSel = document.getElementById("facultyFilter");
  const roomSel = document.getElementById("roomFilter");
  const courseSel = document.getElementById("courseFilter");
  const cohortSel = document.getElementById("cohortFilter");

  if (facSel) {
    facSel.innerHTML =
      `<option value="ALL">All Faculty</option>` +
      data.faculty
        .map((f) => `<option value="${escapeHtml(f.faculty_id)}">${escapeHtml(f.name)} (${escapeHtml(f.faculty_id)})</option>`)
        .join("");
  }

  if (roomSel) {
    roomSel.innerHTML =
      `<option value="ALL">All Classrooms</option>` +
      data.rooms
        .map(
          (r) =>
            `<option value="${escapeHtml(r.room_id)}">${escapeHtml(r.room_name)} [${r.is_lab ? "Lab" : "Room"}, cap ${r.capacity}]</option>`
        )
        .join("");
  }

  if (courseSel) {
    courseSel.innerHTML =
      `<option value="ALL">All Courses</option>` +
      data.courses
        .map((c) => `<option value="${escapeHtml(c.course_id)}">${escapeHtml(c.course_id)} — ${escapeHtml(c.course_name)}</option>`)
        .join("");
  }

  if (cohortSel) {
    cohortSel.innerHTML =
      `<option value="ALL">All Cohorts</option>` +
      data.cohorts
        .map((c) => `<option value="${escapeHtml(c.cohort_id)}">${escapeHtml(c.cohort_name)}</option>`)
        .join("");
  }
}

function clearFilters() {
  STATE.filters = { faculty: "ALL", room: "ALL", course: "ALL", cohort: "ALL", day: "ALL" };
  ["facultyFilter", "roomFilter", "courseFilter", "cohortFilter", "dayFilter"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = "ALL";
  });
  fetchFilteredTimetable();
}

function getOrderedTimeslotPeriods() {
  const slots = STATE.dataset?.timeslots || [];
  if (slots.length === 0) {
    return [
      { label: "09:00 - 10:00", index: 0 },
      { label: "10:00 - 11:00", index: 1 },
      { label: "11:15 - 12:15", index: 2 },
      { label: "13:30 - 14:30", index: 3 },
      { label: "14:30 - 15:30", index: 4 }
    ];
  }
  const seen = new Map();
  [...slots]
    .sort((a, b) => a.slot_index - b.slot_index)
    .forEach((t) => {
      const label = `${t.start_time} - ${t.end_time}`;
      if (!seen.has(label)) seen.set(label, seen.size);
    });
  return Array.from(seen.entries()).map(([label, index]) => ({ label, index }));
}

function getCategoryClass(category) {
  switch (category) {
    case "Lab":
      return "cat-lab";
    case "Mathematics":
      return "cat-math";
    case "Electronics":
      return "cat-elec";
    case "Engineering & Science":
      return "cat-eng";
    case "Computer Science":
      return "cat-cs";
    default:
      return "cat-core";
  }
}

function renderTimetableView() {
  const entries = STATE.filteredEntries || [];
  setText("filteredSessionsCount", `${entries.length} ${entries.length === 1 ? "class" : "classes"} displayed`);

  const badge = document.getElementById("ttStatusBadge");
  if (badge && STATE.activeMetrics) {
    if (STATE.activeMetrics.hard_violations_count === 0) {
      badge.className = "status-badge is-success";
      badge.textContent = "Conflict-Free";
    } else {
      badge.className = "status-badge is-danger";
      badge.textContent = `${STATE.activeMetrics.hard_violations_count} Conflict(s)`;
    }
  }

  // Active filter summary text
  const parts = [];
  if (STATE.filters.faculty !== "ALL") parts.push(`Faculty: ${STATE.filters.faculty}`);
  if (STATE.filters.room !== "ALL") parts.push(`Room: ${STATE.filters.room}`);
  if (STATE.filters.course !== "ALL") parts.push(`Course: ${STATE.filters.course}`);
  if (STATE.filters.cohort !== "ALL") parts.push(`Cohort: ${STATE.filters.cohort}`);
  if (STATE.filters.day !== "ALL") parts.push(`Day: ${DAY_LABELS[STATE.filters.day] || STATE.filters.day}`);
  setText("activeFilterSummary", parts.length > 0 ? `(${parts.join(" • ")})` : "");

  const gridCard = document.getElementById("timetableGridCard");
  const groupedBox = document.getElementById("groupedScheduleContainer");

  const shouldGroup =
    (STATE.viewMode === "faculty" && STATE.filters.faculty === "ALL") ||
    (STATE.viewMode === "room" && STATE.filters.room === "ALL") ||
    (STATE.viewMode === "cohort" && STATE.filters.cohort === "ALL");

  if (shouldGroup) {
    gridCard?.classList.add("hidden");
    groupedBox?.classList.remove("hidden");
    renderGroupedSchedule(STATE.viewMode, entries);
  } else {
    groupedBox?.classList.add("hidden");
    gridCard?.classList.remove("hidden");
    renderWeeklyGrid(entries);
  }
}

function renderWeeklyGrid(entries) {
  const thead = document.getElementById("timetableHead");
  const tbody = document.getElementById("timetableBody");
  if (!thead || !tbody) return;

  const displayDays =
    STATE.filters.day !== "ALL" && DAY_LABELS[STATE.filters.day]
      ? [STATE.filters.day]
      : ORDERED_DAYS;

  thead.innerHTML = `
    <tr>
      <th class="col-time">Time Slot</th>
      ${displayDays.map((d) => `<th>${DAY_LABELS[d]}</th>`).join("")}
    </tr>
  `;

  if (entries.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="${displayDays.length + 1}" class="empty-table-msg">
          No scheduled classes match the current filters. Try clearing filters or generating a timetable.
        </td>
      </tr>
    `;
    return;
  }

  const periods = getOrderedTimeslotPeriods();
  const periodMap = new Map(periods.map((p) => [p.label, p.index]));

  const gridMap = {};
  entries.forEach((entry) => {
    const label = `${entry.start_time} - ${entry.end_time}`;
    const pIdx = periodMap.has(label) ? periodMap.get(label) : 0;
    const key = `${entry.day}_${pIdx}`;
    if (!gridMap[key]) gridMap[key] = [];
    gridMap[key].push(entry);
  });

  tbody.innerHTML = "";
  periods.forEach((slot, slotIdx) => {
    const tr = document.createElement("tr");

    const timeTd = document.createElement("td");
    timeTd.className = "time-cell";
    timeTd.innerHTML = `
      ${escapeHtml(slot.label)}
      <span class="time-period-label">Period ${slotIdx + 1}</span>
    `;
    tr.appendChild(timeTd);

    displayDays.forEach((day) => {
      const td = document.createElement("td");
      const sessions = gridMap[`${day}_${slotIdx}`] || [];

      if (sessions.length === 0) {
        td.innerHTML = `<div class="empty-slot">&mdash;</div>`;
      } else {
        const list = document.createElement("div");
        list.className = "slot-sessions";
        sessions.forEach((entry) => list.appendChild(buildClassCard(entry)));
        td.appendChild(list);
      }
      tr.appendChild(td);
    });

    tbody.appendChild(tr);
  });
}

function buildClassCard(entry) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = `class-card ${getCategoryClass(entry.course_category)}`;
  btn.setAttribute("data-assignment-id", entry.assignment_id);
  btn.innerHTML = `
    <div class="class-card-top">
      <span class="class-code">${escapeHtml(entry.course_id)}</span>
      <span class="class-time-pill">${escapeHtml(entry.start_time)}–${escapeHtml(entry.end_time)}</span>
    </div>
    <div class="class-name">${escapeHtml(entry.course_name)}</div>
    <div class="class-meta">
      <span><strong>Room:</strong> ${escapeHtml(entry.room_name)}</span>
      <span><strong>Faculty:</strong> ${escapeHtml(entry.faculty_name)}</span>
      <span><strong>Cohort:</strong> ${escapeHtml(entry.cohort_name)}</span>
    </div>
  `;
  btn.addEventListener("click", () => openDetailModal(entry));
  return btn;
}

function renderGroupedSchedule(mode, entries) {
  const container = document.getElementById("groupedScheduleContainer");
  if (!container || !STATE.dataset) return;

  const dayRank = { Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };
  const sortEntries = (list) =>
    [...list].sort((a, b) => {
      const d = (dayRank[a.day] || 9) - (dayRank[b.day] || 9);
      return d !== 0 ? d : a.start_time.localeCompare(b.start_time);
    });

  let groups = [];
  if (mode === "faculty") {
    groups = STATE.dataset.faculty.map((f) => ({
      id: f.faculty_id,
      title: f.name,
      sub: `${f.department} • Max ${f.max_hours_per_week} hrs/wk`,
      items: sortEntries(entries.filter((e) => e.faculty_id === f.faculty_id)),
      filterKey: "faculty"
    }));
  } else if (mode === "room") {
    groups = STATE.dataset.rooms.map((r) => ({
      id: r.room_id,
      title: `${r.room_name} (${r.room_id})`,
      sub: `${r.building} • Capacity ${r.capacity} • ${r.is_lab ? "Lab" : "Lecture Hall"}`,
      items: sortEntries(entries.filter((e) => e.room_id === r.room_id)),
      filterKey: "room"
    }));
  } else {
    groups = STATE.dataset.cohorts.map((c) => ({
      id: c.cohort_id,
      title: c.cohort_name,
      sub: `${c.department} • ${c.size} students`,
      items: sortEntries(entries.filter((e) => e.cohort_id === c.cohort_id)),
      filterKey: "cohort"
    }));
  }

  container.innerHTML = "";
  groups.forEach((g) => {
    const card = document.createElement("div");
    card.className = "entity-card";

    const header = document.createElement("div");
    header.className = "entity-card-header";
    header.innerHTML = `
      <div>
        <div class="entity-card-title">${escapeHtml(g.title)}</div>
        <div class="entity-card-sub">${escapeHtml(g.sub)}</div>
      </div>
      <span class="status-badge">${g.items.length} classes</span>
    `;
    card.appendChild(header);

    const body = document.createElement("div");
    body.className = "entity-card-body";
    if (g.items.length === 0) {
      body.innerHTML = `<p class="muted-text" style="padding:0.5rem 0;">No classes assigned for current filters.</p>`;
    } else {
      g.items.forEach((entry) => {
        const entryBtn = buildClassCard(entry);
        const top = entryBtn.querySelector(".class-time-pill");
        if (top) top.textContent = `${entry.day} ${entry.start_time}–${entry.end_time}`;
        body.appendChild(entryBtn);
      });
    }
    card.appendChild(body);
    container.appendChild(card);
  });
}

// ---------------------------------------------------------------------------
// Read-Only Class Details Modal
// ---------------------------------------------------------------------------

function openDetailModal(entry) {
  const modal = document.getElementById("classDetailModal");
  const body = document.getElementById("classDetailBody");
  if (!modal || !body) return;

  setText("detailCategoryBadge", entry.course_category || (entry.requires_lab ? "Lab" : "Course"));
  setText("detailModalTitle", `${entry.course_id} — ${entry.course_name}`);

  const violationsHtml =
    entry.related_violations && entry.related_violations.length > 0
      ? entry.related_violations
          .map(
            (v) => `
            <div class="violation-item${v.violation_type === "HARD" ? " is-hard" : ""}">
              <span class="violation-tag">${escapeHtml(v.violation_type)}</span>
              <strong>${escapeHtml(v.code)}:</strong> ${escapeHtml(v.description)}
            </div>
          `
          )
          .join("")
      : `<div class="status-badge is-success">No scheduling conflicts detected for this session</div>`;

  body.innerHTML = `
    <div>
      <div class="detail-section-title">Scheduled Day &amp; Time</div>
      <div class="detail-grid">
        <div class="detail-box">
          <span class="detail-box-label">Day</span>
          <span class="detail-box-value">${escapeHtml(DAY_LABELS[entry.day] || entry.day)}</span>
        </div>
        <div class="detail-box">
          <span class="detail-box-label">Time Slot</span>
          <span class="detail-box-value">${escapeHtml(entry.start_time)} – ${escapeHtml(entry.end_time)}</span>
        </div>
      </div>
    </div>

    <div>
      <div class="detail-section-title">Course Details</div>
      <div class="detail-grid">
        <div class="detail-box">
          <span class="detail-box-label">Course Code &amp; Credits</span>
          <span class="detail-box-value">${escapeHtml(entry.course_id)} (${entry.course_credits} credits)</span>
        </div>
        <div class="detail-box">
          <span class="detail-box-label">Session Type</span>
          <span class="detail-box-value">${entry.requires_lab ? "Laboratory Session" : "Lecture Session"}</span>
        </div>
      </div>
    </div>

    <div>
      <div class="detail-section-title">Faculty Information</div>
      <div class="detail-grid">
        <div class="detail-box">
          <span class="detail-box-label">Instructor</span>
          <span class="detail-box-value">${escapeHtml(entry.faculty_name)} (${escapeHtml(entry.faculty_id)})</span>
        </div>
        <div class="detail-box">
          <span class="detail-box-label">Department &amp; Limit</span>
          <span class="detail-box-value">${escapeHtml(entry.faculty_department || "N/A")} • ${entry.faculty_max_hours} hrs/wk</span>
        </div>
      </div>
    </div>

    <div>
      <div class="detail-section-title">Classroom &amp; Student Cohort</div>
      <div class="detail-grid">
        <div class="detail-box">
          <span class="detail-box-label">Classroom</span>
          <span class="detail-box-value">${escapeHtml(entry.room_name)} (${escapeHtml(entry.room_building || entry.room_id)}, cap ${entry.room_capacity})</span>
        </div>
        <div class="detail-box">
          <span class="detail-box-label">Student Cohort</span>
          <span class="detail-box-value">${escapeHtml(entry.cohort_name)} (${entry.cohort_size} students)</span>
        </div>
      </div>
    </div>

    <div>
      <div class="detail-section-title">Relevant Constraints</div>
      <div class="violations-list">${violationsHtml}</div>
    </div>
  `;

  modal.classList.remove("hidden");
}

function closeDetailModal() {
  document.getElementById("classDetailModal")?.classList.add("hidden");
}

// ---------------------------------------------------------------------------
// Optimization Results & Dataset Rendering
// ---------------------------------------------------------------------------

function applyLoadedDataset(data) {
  STATE.dataset = data;
  STATE.activeDatasetName = data.dataset_name || "default";
  STATE.filters = { faculty: "ALL", room: "ALL", course: "ALL", cohort: "ALL", day: "ALL" };

  if (STATE.activeDatasetName === "custom") ensureCustomOptionExists();
  syncDatasetSelects(STATE.activeDatasetName);

  updateDatasetValidationStatus(data);
  setText("kpiTotalCourses", data.courses_count);
  setText("kpiTotalFaculty", data.faculty_count);
  setText("kpiTotalRooms", data.rooms_count);
  setText("kpiRequiredSessions", data.total_required_sessions);
  setText("dsCoursesCount", data.courses_count);
  setText("dsRoomsCount", data.rooms_count);
  setText("dsFacultyCount", data.faculty_count);
  setText("dsCohortsCount", data.cohorts_count);
  setText("dsSlotsCount", data.timeslots_count);

  populateFilterSelects(data);
  renderDatasetTable(STATE.activeDatasetSubtab);
}

function ensureCustomOptionExists() {
  ["topbarDatasetSelect", "datasetPageSelect"].forEach((id) => {
    const sel = document.getElementById(id);
    if (!sel) return;
    if (![...sel.options].some((o) => o.value === "custom")) {
      const opt = document.createElement("option");
      opt.value = "custom";
      opt.text = "Custom Uploaded Dataset";
      sel.add(opt);
    }
  });
}

function syncDatasetSelects(name) {
  ["topbarDatasetSelect", "datasetPageSelect"].forEach((id) => {
    const sel = document.getElementById(id);
    if (sel) sel.value = name;
  });
}

function updateDatasetValidationStatus(data) {
  const badge = document.getElementById("datasetValidationBadge");
  const errBox = document.getElementById("datasetValidationErrors");
  if (!badge || !errBox) return;

  if (data.is_valid) {
    badge.className = "status-badge is-success";
    badge.textContent = "Valid Dataset";
    errBox.classList.add("hidden");
    errBox.innerHTML = "";
  } else {
    badge.className = "status-badge is-danger";
    badge.textContent = `${data.validation_errors.length} Validation Issue(s)`;
    errBox.classList.remove("hidden");
    errBox.innerHTML = data.validation_errors.map((e) => `<div>&bull; ${escapeHtml(e)}</div>`).join("");
  }
}

function renderDatasetTable(category) {
  const thead = document.getElementById("datasetThead");
  const tbody = document.getElementById("datasetTbody");
  if (!thead || !tbody || !STATE.dataset) return;

  const facMap = new Map(STATE.dataset.faculty.map((f) => [f.faculty_id, f.name]));
  const cohMap = new Map(STATE.dataset.cohorts.map((c) => [c.cohort_id, c.cohort_name]));

  if (category === "courses") {
    thead.innerHTML = `<tr><th>Code</th><th>Course Name</th><th>Cohort</th><th>Faculty</th><th>Credits</th><th>Lab</th></tr>`;
    tbody.innerHTML = STATE.dataset.courses
      .map(
        (c) => `
        <tr>
          <td><strong>${escapeHtml(c.course_id)}</strong></td>
          <td>${escapeHtml(c.course_name)}</td>
          <td>${escapeHtml(cohMap.get(c.cohort_id) || c.cohort_id)}</td>
          <td>${escapeHtml(facMap.get(c.faculty_id) || c.faculty_id)}</td>
          <td>${c.credits}</td>
          <td>${c.requires_lab ? "Yes" : "No"}</td>
        </tr>`
      )
      .join("");
  } else if (category === "rooms") {
    thead.innerHTML = `<tr><th>Room ID</th><th>Room Name</th><th>Capacity</th><th>Type</th><th>Building</th></tr>`;
    tbody.innerHTML = STATE.dataset.rooms
      .map(
        (r) => `
        <tr>
          <td><strong>${escapeHtml(r.room_id)}</strong></td>
          <td>${escapeHtml(r.room_name)}</td>
          <td>${r.capacity} seats</td>
          <td>${r.is_lab ? "Lab" : "Lecture Hall"}</td>
          <td>${escapeHtml(r.building)}</td>
        </tr>`
      )
      .join("");
  } else if (category === "faculty") {
    thead.innerHTML = `<tr><th>Faculty ID</th><th>Name</th><th>Department</th><th>Max Hrs/Wk</th><th>Available Days</th></tr>`;
    tbody.innerHTML = STATE.dataset.faculty
      .map(
        (f) => `
        <tr>
          <td><strong>${escapeHtml(f.faculty_id)}</strong></td>
          <td>${escapeHtml(f.name)}</td>
          <td>${escapeHtml(f.department)}</td>
          <td>${f.max_hours_per_week} hrs</td>
          <td>${escapeHtml(f.available_days.join(", "))}</td>
        </tr>`
      )
      .join("");
  } else if (category === "cohorts") {
    thead.innerHTML = `<tr><th>Cohort ID</th><th>Cohort Name</th><th>Students</th><th>Department</th></tr>`;
    tbody.innerHTML = STATE.dataset.cohorts
      .map(
        (c) => `
        <tr>
          <td><strong>${escapeHtml(c.cohort_id)}</strong></td>
          <td>${escapeHtml(c.cohort_name)}</td>
          <td>${c.size}</td>
          <td>${escapeHtml(c.department)}</td>
        </tr>`
      )
      .join("");
  } else if (category === "timeslots") {
    thead.innerHTML = `<tr><th>Timeslot ID</th><th>Day</th><th>Start Time</th><th>End Time</th><th>Period</th></tr>`;
    tbody.innerHTML = STATE.dataset.timeslots
      .map(
        (t) => `
        <tr>
          <td><strong>${escapeHtml(t.timeslot_id)}</strong></td>
          <td>${escapeHtml(DAY_LABELS[t.day] || t.day)}</td>
          <td>${escapeHtml(t.start_time)}</td>
          <td>${escapeHtml(t.end_time)}</td>
          <td>${t.slot_index + 1}</td>
        </tr>`
      )
      .join("");
  }
}

function renderResultsMetrics() {
  const m = STATE.activeMetrics;
  if (!m) return;

  setText(
    "resultsSubtitle",
    `Latest run: ${STATE.activeAlgorithm} on the ${formatDatasetLabel(STATE.activeDatasetName)} dataset.`
  );
  setText("resFitnessVal", m.fitness_score);
  setText("resHardVal", m.hard_violations_count);
  setText("resSoftVal", m.soft_penalties_score);
  setText("resTimeVal", `${m.execution_time_ms.toFixed(1)} ms`);
  setText("resUtilVal", `${m.room_utilization_pct}%`);

  const hardEl = document.getElementById("resHardVal");
  if (hardEl) {
    hardEl.style.color = m.hard_violations_count === 0 ? "var(--success-text)" : "var(--danger-text)";
  }

  const violBadge = document.getElementById("resultsViolationBadge");
  const violList = document.getElementById("resultsViolationsList");
  const violations = STATE.activeViolations || [];

  if (violBadge) {
    if (m.hard_violations_count === 0 && violations.length === 0) {
      violBadge.className = "status-badge is-success";
      violBadge.textContent = "No issues";
    } else if (m.hard_violations_count === 0) {
      violBadge.className = "status-badge is-warning";
      violBadge.textContent = `${violations.length} soft penalty item(s)`;
    } else {
      violBadge.className = "status-badge is-danger";
      violBadge.textContent = `${m.hard_violations_count} hard conflict(s)`;
    }
  }

  if (violList) {
    if (violations.length === 0) {
      violList.innerHTML = `<p class="muted-text">Conflict-free schedule with zero constraint violations.</p>`;
    } else {
      violList.innerHTML = violations
        .map(
          (v) => `
          <div class="violation-item${v.violation_type === "HARD" ? " is-hard" : ""}">
            <span class="violation-tag">${escapeHtml(v.violation_type)}</span>
            <strong>${escapeHtml(v.code)}:</strong> ${escapeHtml(v.description)}
          </div>`
        )
        .join("");
    }
  }
}

function renderComparisonSection() {
  const base = STATE.lastGreedyResult?.metrics || null;
  const ga = STATE.lastGaResult?.metrics || null;

  setText("cmpBaseFit", base ? `${base.fitness_score} / 1000` : "--");
  setText("cmpBaseHard", base ? base.hard_violations_count : "--");
  setText("cmpBaseSoft", base ? `${base.soft_penalties_score} pts` : "--");
  setText("cmpBaseTime", base ? `${base.execution_time_ms.toFixed(1)} ms` : "--");
  setText("cmpBaseUtil", base ? `${base.room_utilization_pct}%` : "--");

  setText("cmpGaFit", ga ? `${ga.fitness_score} / 1000` : "--");
  setText("cmpGaHard", ga ? ga.hard_violations_count : "--");
  setText("cmpGaSoft", ga ? `${ga.soft_penalties_score} pts` : "--");
  setText("cmpGaTime", ga ? `${ga.execution_time_ms.toFixed(1)} ms` : "--");
  setText("cmpGaUtil", ga ? `${ga.room_utilization_pct}%` : "--");

  const summaryEl = document.getElementById("compareSummaryText");
  const winnerBadge = document.getElementById("compareWinnerBadge");

  if (base && ga) {
    const diff = (ga.fitness_score - base.fitness_score).toFixed(2);
    const winner =
      STATE.comparisonSummary?.winner ||
      (ga.fitness_score >= base.fitness_score ? "Genetic Algorithm" : "Greedy Algorithm");
    if (summaryEl) {
      summaryEl.textContent =
        ga.fitness_score >= base.fitness_score
          ? `Genetic Algorithm improved fitness by +${diff} points over Greedy.`
          : `Greedy achieved a higher fitness score by ${Math.abs(Number(diff)).toFixed(2)} points.`;
    }
    if (winnerBadge) {
      winnerBadge.className = "status-badge is-success";
      winnerBadge.textContent = `Higher Score: ${winner}`;
      winnerBadge.classList.remove("hidden");
    }
  } else {
    if (summaryEl) {
      summaryEl.textContent = 'Click "Compare Greedy vs Genetic Algorithm" to evaluate both algorithms side by side.';
    }
    if (winnerBadge) winnerBadge.classList.add("hidden");
  }
}

function renderCharts() {
  renderComparisonBarChart();
  renderConvergenceChart(STATE.lastGaResult?.convergence_history || []);
}

function renderComparisonBarChart() {
  const canvas = document.getElementById("comparisonBarCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  const baseFit = STATE.lastGreedyResult?.metrics?.fitness_score;
  const gaFit = STATE.lastGaResult?.metrics?.fitness_score;

  if (baseFit === undefined && gaFit === undefined) {
    drawEmptyCanvasMessage(ctx, w, h, "Run a schedule or comparison to view fitness scores.");
    return;
  }

  const padLeft = 48;
  const padRight = 24;
  const padTop = 24;
  const padBottom = 38;
  const chartW = w - padLeft - padRight;
  const chartH = h - padTop - padBottom;
  const maxVal = 1000;

  ctx.strokeStyle = "#E2E8F0";
  ctx.lineWidth = 1;
  ctx.fillStyle = "#64748B";
  ctx.font = "11px Inter, sans-serif";
  ctx.textAlign = "right";

  for (let i = 0; i <= 4; i++) {
    const val = (maxVal / 4) * (4 - i);
    const y = padTop + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(padLeft, y);
    ctx.lineTo(w - padRight, y);
    ctx.stroke();
    ctx.fillText(String(val), padLeft - 8, y + 4);
  }

  const bars = [
    { label: "Greedy Algorithm", value: baseFit, color: "#64748B" },
    { label: "Genetic Algorithm", value: gaFit, color: "#1E3A8A" }
  ];

  const slotW = chartW / bars.length;
  const barW = Math.min(84, slotW * 0.45);
  ctx.textAlign = "center";

  bars.forEach((bar, idx) => {
    const centerX = padLeft + slotW * idx + slotW / 2;
    const x = centerX - barW / 2;
    if (bar.value !== undefined) {
      const barH = Math.max(2, (Math.min(bar.value, maxVal) / maxVal) * chartH);
      const y = padTop + chartH - barH;
      ctx.fillStyle = bar.color;
      ctx.fillRect(x, y, barW, barH);
      ctx.fillStyle = "#0F172A";
      ctx.font = "600 12px Inter, sans-serif";
      ctx.fillText(String(bar.value), centerX, y - 6);
    } else {
      ctx.fillStyle = "#94A3B8";
      ctx.font = "11px Inter, sans-serif";
      ctx.fillText("Not run yet", centerX, padTop + chartH - 12);
    }
    ctx.fillStyle = "#475569";
    ctx.font = "12px Inter, sans-serif";
    ctx.fillText(bar.label, centerX, h - 12);
  });
}

function renderConvergenceChart(history) {
  const canvas = document.getElementById("convergenceCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (!history || history.length === 0) {
    drawEmptyCanvasMessage(ctx, w, h, "Run the Genetic Algorithm to see progress across generations.");
    return;
  }

  const padLeft = 48;
  const padRight = 20;
  const padTop = 20;
  const padBottom = 34;
  const chartW = w - padLeft - padRight;
  const chartH = h - padTop - padBottom;

  const maxFit = Math.max(...history.map((pt) => pt.best_fitness), 1000);
  const minFit = Math.min(...history.map((pt) => pt.avg_fitness ?? pt.best_fitness), 0);
  const span = maxFit - minFit || 1;

  ctx.strokeStyle = "#E2E8F0";
  ctx.lineWidth = 1;
  ctx.fillStyle = "#64748B";
  ctx.font = "11px Inter, sans-serif";
  ctx.textAlign = "right";

  for (let i = 0; i <= 4; i++) {
    const y = padTop + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(padLeft, y);
    ctx.lineTo(w - padRight, y);
    ctx.stroke();
    ctx.fillText(String(Math.round(maxFit - (span / 4) * i)), padLeft - 8, y + 4);
  }

  ctx.textAlign = "center";
  const lastGen = history[history.length - 1]?.generation ?? history.length;
  ctx.fillText(`Generations (1 to ${lastGen})`, padLeft + chartW / 2, h - 10);

  const toPoints = (getter) =>
    history.map((pt, idx) => ({
      x: padLeft + (chartW / (history.length - 1 || 1)) * idx,
      y: padTop + chartH - ((getter(pt) - minFit) / span) * chartH
    }));

  if (history[0].avg_fitness !== undefined) {
    drawLine(ctx, toPoints((pt) => pt.avg_fitness), "#94A3B8", 2, true);
  }
  drawLine(ctx, toPoints((pt) => pt.best_fitness), "#1E3A8A", 2.5, false);
}

function drawLine(ctx, points, color, width, dashed) {
  if (points.length === 0) return;
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  ctx.setLineDash(dashed ? [4, 4] : []);
  ctx.beginPath();
  ctx.moveTo(points[0].x, points[0].y);
  for (let i = 1; i < points.length; i++) ctx.lineTo(points[i].x, points[i].y);
  ctx.stroke();
  ctx.setLineDash([]);
}

function drawEmptyCanvasMessage(ctx, w, h, message) {
  ctx.fillStyle = "#64748B";
  ctx.font = "13px Inter, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(message, w / 2, h / 2);
}

function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value;
}

function formatDatasetLabel(name) {
  const map = {
    default: "Default (Small)",
    small: "Small",
    medium: "Medium",
    large: "Large",
    custom: "Custom"
  };
  return map[name] || name;
}
