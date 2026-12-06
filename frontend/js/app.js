/**
 * Galgotias University — Interactive Timetable Dashboard Controller
 * Vanilla JavaScript + FastAPI REST Integration (zero hardcoded sample data).
 */

const API_BASE =
  window.location.protocol === "file:"
    ? "http://127.0.0.1:8000"
    : window.location.origin;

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
  timetable: {
    title: "Timetable Studio",
    subtitle: "Generate and optimize conflict-free academic timetables."
  },
  assistant: {
    title: "AI Assistant",
    subtitle: "Live dataset & constraint-aware scheduling advisor (English, Hindi & Hinglish)"
  },
  analytics: {
    title: "Analytics & Visualization",
    subtitle: "Greedy vs GA Benchmarks, ANN Quality Predictor, Room Utilization & Faculty Workload"
  },
  dataset: {
    title: "Dataset & Validation",
    subtitle: "Manage University Datasets & Validate Custom CSV Uploads"
  }
};

const STATE = {
  activeView: "timetable",
  viewMode: "overall", // "overall" | "faculty" | "room" | "cohort"
  activeDatasetName: "default",
  dataset: null,
  dashboardStats: null,
  analyticsData: null,
  chartInstances: {},
  analyticsFilters: {
    facultySearch: "",
    facultyStatus: "ALL",
    unschedSearch: "",
    facultyId: "ALL",
    roomId: "ALL",
    courseId: "ALL",
    cohortId: "ALL",
    day: "ALL"
  },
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
    switchView("timetable");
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

  // Analytics controls & filters
  document.getElementById("refreshAnalyticsBtn")?.addEventListener("click", fetchAnalytics);
  document.getElementById("exportAnalyticsPdfBtn")?.addEventListener("click", exportAnalyticsPdfReport);
  document.getElementById("exportAnalyticsCsvSelect")?.addEventListener("change", (e) => {
    if (e.target.value) {
      exportAnalyticsCsvReport(e.target.value);
      e.target.value = "";
    }
  });
  document.getElementById("exportUnschedCsvBtn")?.addEventListener("click", () => {
    exportAnalyticsCsvReport("unscheduled-classes");
  });
  document.getElementById("analyticsRunExpBtn")?.addEventListener("click", runComparison);
  document.getElementById("resetAnalyticsFiltersBtn")?.addEventListener("click", resetAnalyticsFilters);

  document.getElementById("analyticsGlobalDay")?.addEventListener("change", (e) => {
    STATE.analyticsFilters.day = e.target.value;
    const roomDayEl = document.getElementById("analyticsDayFilter");
    if (roomDayEl) roomDayEl.value = e.target.value;
    fetchAnalytics();
  });
  document.getElementById("analyticsGlobalFaculty")?.addEventListener("change", (e) => {
    STATE.analyticsFilters.facultyId = e.target.value;
    fetchAnalytics();
  });
  document.getElementById("analyticsGlobalRoom")?.addEventListener("change", (e) => {
    STATE.analyticsFilters.roomId = e.target.value;
    const roomEl = document.getElementById("analyticsRoomFilter");
    if (roomEl) roomEl.value = e.target.value;
    fetchAnalytics();
  });
  document.getElementById("analyticsGlobalCourse")?.addEventListener("change", (e) => {
    STATE.analyticsFilters.courseId = e.target.value;
    fetchAnalytics();
  });
  document.getElementById("analyticsGlobalCohort")?.addEventListener("change", (e) => {
    STATE.analyticsFilters.cohortId = e.target.value;
    fetchAnalytics();
  });

  document.getElementById("analyticsFacSearch")?.addEventListener("input", (e) => {
    STATE.analyticsFilters.facultySearch = e.target.value.trim().toLowerCase();
    renderFacultyAnalyticsSection();
  });
  document.getElementById("analyticsFacStatusFilter")?.addEventListener("change", (e) => {
    STATE.analyticsFilters.facultyStatus = e.target.value;
    renderFacultyAnalyticsSection();
  });
  document.getElementById("analyticsRoomFilter")?.addEventListener("change", (e) => {
    STATE.analyticsFilters.roomId = e.target.value;
    const gRoom = document.getElementById("analyticsGlobalRoom");
    if (gRoom) gRoom.value = e.target.value;
    fetchAnalytics();
  });
  document.getElementById("analyticsDayFilter")?.addEventListener("change", (e) => {
    STATE.analyticsFilters.day = e.target.value;
    const gDay = document.getElementById("analyticsGlobalDay");
    if (gDay) gDay.value = e.target.value;
    fetchAnalytics();
  });
  document.getElementById("unschedSearchInput")?.addEventListener("input", (e) => {
    STATE.analyticsFilters.unschedSearch = e.target.value.trim().toLowerCase();
    renderUnscheduledAnalyticsSection();
  });

  // AI Timetable Assistant Chatbot & ANN Refresh
  initAssistantChat();
  document.getElementById("refreshAnnBtn")?.addEventListener("click", fetchAnnPrediction);
  document.getElementById("toggleGaSettingsBtn")?.addEventListener("click", () => {
    const panel = document.getElementById("gaSettingsPanel");
    const btn = document.getElementById("toggleGaSettingsBtn");
    if (panel) {
      const hidden = panel.classList.toggle("hidden");
      if (btn) btn.setAttribute("aria-expanded", String(!hidden));
    }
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

  // Hide floating quick-launcher when already inside AI Assistant workspace
  const fab = document.getElementById("assistantFabBtn");
  if (fab) fab.classList.toggle("hidden", viewName === "assistant");

  if (viewName === "assistant") {
    if (ASSISTANT_HISTORY.length === 0) resetAssistantConversation();
    document.getElementById("assistantInput")?.focus();
  } else if (viewName === "analytics") {
    if (STATE.analyticsData) {
      renderAnalyticsDashboard();
    } else {
      fetchAnalytics();
    }
    renderSoftPenaltiesChart();
    fetchAnnPrediction();
    fetchExperimentsAnalytics();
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

  await Promise.all([refreshDashboardStats(), fetchFilteredTimetable(), fetchAnalytics()]);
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
    const facOpts =
      `<option value="ALL">All Faculty</option>` +
      data.faculty
        .map((f) => `<option value="${escapeHtml(f.faculty_id)}">${escapeHtml(f.name)} (${escapeHtml(f.faculty_id)})</option>`)
        .join("");
    facSel.innerHTML = facOpts;
    const gFac = document.getElementById("analyticsGlobalFaculty");
    if (gFac) gFac.innerHTML = facOpts;
  }

  if (roomSel) {
    const roomOpts =
      `<option value="ALL">All Classrooms</option>` +
      data.rooms
        .map(
          (r) =>
            `<option value="${escapeHtml(r.room_id)}">${escapeHtml(r.room_name)} [${r.is_lab ? "Lab" : "Room"}, cap ${r.capacity}]</option>`
        )
        .join("");
    roomSel.innerHTML = roomOpts;
    const analyticsRoomSel = document.getElementById("analyticsRoomFilter");
    if (analyticsRoomSel) analyticsRoomSel.innerHTML = roomOpts;
    const gRoom = document.getElementById("analyticsGlobalRoom");
    if (gRoom) gRoom.innerHTML = roomOpts;
  }

  if (courseSel) {
    const courseOpts =
      `<option value="ALL">All Courses</option>` +
      data.courses
        .map((c) => `<option value="${escapeHtml(c.course_id)}">${escapeHtml(c.course_id)} — ${escapeHtml(c.course_name)}</option>`)
        .join("");
    courseSel.innerHTML = courseOpts;
    const gCourse = document.getElementById("analyticsGlobalCourse");
    if (gCourse) gCourse.innerHTML = courseOpts;
  }

  if (cohortSel) {
    const cohortOpts =
      `<option value="ALL">All Cohorts</option>` +
      data.cohorts
        .map((c) => `<option value="${escapeHtml(c.cohort_id)}">${escapeHtml(c.cohort_name)}</option>`)
        .join("");
    cohortSel.innerHTML = cohortOpts;
    const gCohort = document.getElementById("analyticsGlobalCohort");
    if (gCohort) gCohort.innerHTML = cohortOpts;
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

// ---------------------------------------------------------------------------
// Advanced Analytics Dashboard (6 KPIs, Faculty, Rooms, Conflicts & Charts)
// ---------------------------------------------------------------------------

function buildAnalyticsQueryParams() {
  const params = new URLSearchParams();
  params.set("dataset", STATE.activeDatasetName);
  if (STATE.analyticsFilters.facultyId !== "ALL") params.set("faculty_id", STATE.analyticsFilters.facultyId);
  if (STATE.analyticsFilters.roomId !== "ALL") params.set("room_id", STATE.analyticsFilters.roomId);
  if (STATE.analyticsFilters.courseId !== "ALL") params.set("course_id", STATE.analyticsFilters.courseId);
  if (STATE.analyticsFilters.cohortId !== "ALL") params.set("cohort_id", STATE.analyticsFilters.cohortId);
  if (STATE.analyticsFilters.day !== "ALL") params.set("day", STATE.analyticsFilters.day);
  return params.toString();
}

function resetAnalyticsFilters() {
  STATE.analyticsFilters = {
    facultySearch: "",
    facultyStatus: "ALL",
    unschedSearch: "",
    facultyId: "ALL",
    roomId: "ALL",
    courseId: "ALL",
    cohortId: "ALL",
    day: "ALL"
  };
  [
    "analyticsGlobalDay",
    "analyticsGlobalFaculty",
    "analyticsGlobalRoom",
    "analyticsGlobalCourse",
    "analyticsGlobalCohort",
    "analyticsFacStatusFilter",
    "analyticsRoomFilter",
    "analyticsDayFilter"
  ].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = "ALL";
  });
  ["analyticsFacSearch", "unschedSearchInput"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = "";
  });
  fetchAnalytics();
}

async function exportAnalyticsPdfReport() {
  const qs = buildAnalyticsQueryParams();
  await downloadExportFile(
    `${API_BASE}/api/analytics/export/pdf?${qs}`,
    `galgotias_analytics_report_${STATE.activeDatasetName}.pdf`,
    "Generating Analytics PDF report..."
  );
}

async function exportAnalyticsCsvReport(reportType) {
  const qs = buildAnalyticsQueryParams();
  await downloadExportFile(
    `${API_BASE}/api/analytics/export/csv/${encodeURIComponent(reportType)}?${qs}`,
    `analytics_${reportType}_${STATE.activeDatasetName}.csv`,
    `Exporting ${reportType} CSV...`
  );
}

function renderChartJs(canvasId, config) {
  if (typeof window.Chart === "undefined") return false;
  const canvas = document.getElementById(canvasId);
  if (!canvas) return false;
  if (STATE.chartInstances[canvasId]) {
    STATE.chartInstances[canvasId].destroy();
  }
  STATE.chartInstances[canvasId] = new window.Chart(canvas.getContext("2d"), config);
  return true;
}

async function fetchAnalytics() {
  try {
    const qs = buildAnalyticsQueryParams();
    const data = await apiFetchJson(`/api/analytics?${qs}`);
    STATE.analyticsData = data;
    renderAnalyticsDashboard();
    renderSoftPenaltiesChart();
    fetchAnnPrediction();
    fetchExperimentsAnalytics();
  } catch (err) {
    console.error("Analytics fetch error:", err);
    showAlertBanner(`Failed to load analytics: ${err.message}`, { retryFn: fetchAnalytics });
  }
}

async function fetchAnnPrediction() {
  try {
    const data = await apiFetchJson(
      `/api/analytics/ann-prediction?dataset=${encodeURIComponent(STATE.activeDatasetName)}`
    );
    setText("annPredictedVal", `${data.predicted_fitness} / 1000`);
    setText("annActualVal", `${data.actual_fitness} / 1000`);
    setText("annErrorVal", `${data.absolute_error} pts`);
    setText("annStatusVal", data.model_loaded ? "Loaded" : "Unavailable");
    setText("annModelArchSub", `Architecture: ${data.architecture} • Model: ${data.model_path}`);

    const grid = document.getElementById("annFeaturesGrid");
    if (grid && data.features) {
      grid.innerHTML = Object.entries(data.features)
        .map(
          ([key, val]) => `
          <div class="ann-feature-chip">
            <span class="ann-feature-name">${escapeHtml(key.replace(/_/g, " "))}</span>
            <span class="ann-feature-val">${escapeHtml(val)}</span>
          </div>`
        )
        .join("");
    }
  } catch (err) {
    console.warn("ANN prediction skipped:", err);
    setText("annStatusVal", "Error");
  }
}

function renderSoftPenaltiesChart() {
  const bd = STATE.activeMetrics?.objective_breakdown;
  if (!bd) return;
  const labels = [
    "Cohort Idle Gaps",
    "Faculty Idle Gaps",
    "Faculty Workload Balance",
    "Room Capacity Waste",
    "Timeslot Utilization",
    "Course Weekly Spread"
  ];
  const values = [
    bd.cohort_gaps ?? 0,
    bd.faculty_gaps ?? 0,
    bd.faculty_workload_balance ?? 0,
    bd.room_capacity_allocation ?? 0,
    bd.timeslot_utilization ?? 0,
    bd.course_distribution ?? 0
  ];

  const used = renderChartJs("softPenaltiesChart", {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Penalty Points",
          data: values,
          backgroundColor: "#D97706",
          borderRadius: 4
        }
      ]
    },
    options: {
      indexAxis: "y",
      responsive: true,
      plugins: { legend: { display: false } },
      scales: { x: { beginAtZero: true } }
    }
  });
  if (!used) {
    const c = document.getElementById("softPenaltiesChart");
    if (c) drawEmptyCanvasMessage(c.getContext("2d"), c.width, c.height, `Soft penalty total: ${STATE.activeMetrics.soft_penalties_score} pts`);
  }
}

async function fetchExperimentsAnalytics() {
  const tbody = document.getElementById("experimentComparisonTbody");
  try {
    const data = await apiFetchJson("/api/experiments");
    if (!data.available || !Array.isArray(data.comparison) || data.comparison.length === 0) {
      if (tbody) {
        tbody.innerHTML = `<tr><td colspan="8" class="muted-text" style="text-align:center;">Saved experiment CSVs not found.</td></tr>`;
      }
      return;
    }

    if (tbody) {
      tbody.innerHTML = data.comparison
        .map((r) => {
          const hardZero = Number(r.hard_violations) === 0;
          return `
            <tr>
              <td><strong>${escapeHtml(String(r.dataset).toUpperCase())}</strong></td>
              <td>${escapeHtml(r.method)}</td>
              <td>${escapeHtml(r.population_size)}</td>
              <td>${escapeHtml(r.generations)}</td>
              <td><strong>${escapeHtml(r.fitness_score)}</strong></td>
              <td style="color:${hardZero ? "var(--success-text)" : "var(--danger-text)"}">${escapeHtml(r.hard_violations)}</td>
              <td>${escapeHtml(r.soft_violations)} (${escapeHtml(r.soft_penalties)} pts)</td>
              <td>${escapeHtml(r.execution_time_ms)} ms</td>
            </tr>
          `;
        })
        .join("");
    }

    // Dataset-size comparison bar chart (Small / Medium / Large: Greedy vs Best GA Fitness)
    const sizes = ["small", "medium", "large"];
    const greedyFit = sizes.map((sz) => {
      const row = data.comparison.find((r) => r.dataset.toLowerCase() === sz && r.method.toLowerCase().includes("greedy"));
      return row ? Number(row.fitness_score) : 0;
    });
    const bestGaFit = sizes.map((sz) => {
      const row = data.comparison.find((r) => r.dataset.toLowerCase() === sz && r.method.toLowerCase().includes("best ga"));
      return row ? Number(row.fitness_score) : 0;
    });

    renderChartJs("datasetScalingChart", {
      type: "bar",
      data: {
        labels: ["Small (16 courses)", "Medium (32 courses)", "Large (60 courses)"],
        datasets: [
          { label: "Greedy Baseline Fitness", data: greedyFit, backgroundColor: "#64748B", borderRadius: 4 },
          { label: "Best GA Fitness", data: bestGaFit, backgroundColor: "#1E3A8A", borderRadius: 4 }
        ]
      },
      options: {
        responsive: true,
        plugins: { legend: { position: "top" } },
        scales: { y: { beginAtZero: true, max: 1000 } }
      }
    });
  } catch (err) {
    console.warn("Experiment summary fetch skipped:", err);
  }
}

function renderAnalyticsDashboard() {
  const data = STATE.analyticsData;
  if (!data) return;

  setText(
    "analyticsSubtitle",
    `Dataset: ${formatDatasetLabel(data.dataset_name)} • Algorithm: ${data.algorithm || "Not run yet"}`
  );

  // A. Total Scheduled Classes
  const sc = data.kpi.scheduled_classes;
  setText("akpiScheduledMain", `${sc.scheduled_sessions} / ${sc.total_required_sessions}`);
  setText("akpiRequiredVal", sc.total_required_sessions);
  setText("akpiScheduledVal", sc.scheduled_sessions);
  setText("akpiCompletionVal", `${sc.completion_pct}%`);
  setText("akpiCompletionBadge", `${sc.completion_pct}%`);

  // B. Faculty Workload
  const fw = data.kpi.faculty_workload;
  setText("akpiAvgWorkload", `${fw.average_workload_hours} hrs`);
  setText("akpiFacultyActiveBadge", `${fw.assigned_faculty} / ${fw.total_faculty} active`);
  setText("akpiAvgWorkloadSub", `${fw.average_workload_hours} hrs/wk`);
  setText("akpiHighestFac", fw.highest_faculty);
  setText("akpiLowestFac", fw.lowest_faculty);

  // C. Room Utilization
  const ru = data.kpi.room_utilization;
  setText("akpiRoomUtilMain", `${ru.room_utilization_pct}%`);
  setText("akpiRoomsUsedBadge", `${ru.occupied_classrooms} / ${ru.total_classrooms} rooms`);
  setText("akpiUsedSlotsVal", ru.used_room_slots);
  setText("akpiAvailSlotsVal", ru.total_available_room_slots);
  setText("akpiOccupiedRoomsVal", `${ru.occupied_classrooms} / ${ru.total_classrooms}`);

  // D. Scheduling Conflicts
  const cf = data.kpi.scheduling_conflicts;
  setText("akpiHardTotalMain", cf.total_hard_violations);
  setText("akpiConflictTriplet", `${cf.faculty_conflicts} / ${cf.classroom_conflicts} / ${cf.cohort_conflicts}`);
  setText("akpiCapViolVal", cf.capacity_violations);
  setText("akpiAvailViolVal", cf.availability_violations);
  const cBadge = document.getElementById("akpiConflictBadge");
  if (cBadge) {
    cBadge.className = cf.total_hard_violations === 0 ? "status-badge is-success" : "status-badge is-danger";
    cBadge.textContent = cf.total_hard_violations === 0 ? "Conflict-Free" : `${cf.total_hard_violations} Hard`;
  }

  // E. Optimization Score
  const opt = data.kpi.optimization_score;
  setText("akpiFitnessMain", opt.current_fitness !== null ? `${opt.current_fitness} / 1000` : "--");
  setText("akpiBestFitVal", opt.best_fitness !== null ? opt.best_fitness : "--");
  setText("akpiAlgoVal", opt.algorithm);
  setText("akpiGensVal", opt.generations > 0 ? opt.generations : "N/A");
  const impBadge = document.getElementById("akpiImproveBadge");
  if (impBadge) {
    impBadge.textContent = opt.improvement_pct !== null ? `+${opt.improvement_pct}% vs init` : "Live";
  }

  // F. Unscheduled Classes
  const un = data.kpi.unscheduled_classes;
  setText("akpiUnschedMain", un.unscheduled_sessions);
  const unBadge = document.getElementById("akpiUnschedBadge");
  if (unBadge) {
    unBadge.className = un.unscheduled_sessions === 0 ? "status-badge is-success" : "status-badge is-danger";
    unBadge.textContent = un.unscheduled_sessions === 0 ? "Complete" : `${un.unscheduled_courses.length} course(s)`;
  }
  const unBox = document.getElementById("akpiUnschedDetails");
  if (unBox) {
    if (un.unscheduled_courses.length === 0) {
      unBox.innerHTML = `<div><span>Status</span><strong style="color:var(--success-text);">All required sessions scheduled</strong></div>`;
    } else {
      unBox.innerHTML = un.unscheduled_courses
        .slice(0, 3)
        .map(
          (u) =>
            `<div><span>${escapeHtml(u.course_id)} (-${u.missing_sessions})</span><strong>${escapeHtml(u.reasons[0] || "Contention")}</strong></div>`
        )
        .join("");
    }
  }

  // Update applied filters summary
  const af = data.applied_filters || {};
  const activeParts = [];
  if (af.day) activeParts.push(`Day: ${DAY_LABELS[af.day] || af.day}`);
  if (af.faculty_id) activeParts.push(`Faculty: ${af.faculty_id}`);
  if (af.room_id) activeParts.push(`Classroom: ${af.room_id}`);
  if (af.course_id) activeParts.push(`Course: ${af.course_id}`);
  if (af.cohort_id) activeParts.push(`Cohort: ${af.cohort_id}`);
  setText(
    "analyticsAppliedFiltersText",
    activeParts.length > 0 ? `Applied Filters: ${activeParts.join(" • ")}` : "Applied Filters: None (Full Dataset)"
  );

  renderFacultyAnalyticsSection();
  renderRoomAnalyticsSection();
  renderConflictAnalyticsSection();
  renderOptimizationPerformanceSection();
  renderUnscheduledAnalyticsSection();
}

function renderFacultyAnalyticsSection() {
  const data = STATE.analyticsData;
  const tbody = document.getElementById("facultyAnalyticsTbody");
  if (!data || !tbody) return;

  const query = STATE.analyticsFilters.facultySearch;
  const statusFilter = STATE.analyticsFilters.facultyStatus;

  const filtered = (data.faculty_analytics || []).filter((f) => {
    if (query && !f.faculty_name.toLowerCase().includes(query) && !f.faculty_id.toLowerCase().includes(query)) {
      return false;
    }
    if (statusFilter !== "ALL" && f.status !== statusFilter) return false;
    return true;
  });

  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" class="muted-text" style="text-align:center;">No faculty match the current filter.</td></tr>`;
  } else {
    tbody.innerHTML = filtered
      .map((f) => {
        const badgeClass =
          f.status === "Overloaded"
            ? "is-danger"
            : f.status === "High"
            ? "is-warning"
            : f.status === "Balanced"
            ? "is-success"
            : "";
        return `
          <tr>
            <td><strong>${escapeHtml(f.faculty_name)}</strong><div class="muted-text" style="font-size:0.75rem;">${escapeHtml(f.department)}</div></td>
            <td>${f.assigned_classes}</td>
            <td>${f.teaching_hours} hrs</td>
            <td>${f.max_hours_per_week} hrs (${f.utilization_pct}%)</td>
            <td><span class="status-badge ${badgeClass}">${escapeHtml(f.status)}</span></td>
          </tr>
        `;
      })
      .join("");
  }

  renderFacultyWorkloadChart(filtered);
}

function renderFacultyWorkloadChart(rows) {
  const canvas = document.getElementById("facultyWorkloadChart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (!rows || rows.length === 0) {
    drawEmptyCanvasMessage(ctx, w, h, "No faculty workload data to chart.");
    return;
  }

  const display = rows.slice(0, 10);
  const padLeft = 40;
  const padRight = 16;
  const padTop = 22;
  const padBottom = 46;
  const chartW = w - padLeft - padRight;
  const chartH = h - padTop - padBottom;
  const maxHrs = Math.max(...display.map((r) => Math.max(r.teaching_hours, r.max_hours_per_week)), 10);

  ctx.strokeStyle = "#E2E8F0";
  ctx.fillStyle = "#64748B";
  ctx.font = "11px Inter, sans-serif";
  ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const val = Math.round((maxHrs / 4) * (4 - i));
    const y = padTop + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(padLeft, y);
    ctx.lineTo(w - padRight, y);
    ctx.stroke();
    ctx.fillText(`${val}h`, padLeft - 6, y + 4);
  }

  const slotW = chartW / display.length;
  const barW = Math.min(38, slotW * 0.6);
  ctx.textAlign = "center";

  display.forEach((r, idx) => {
    const cx = padLeft + slotW * idx + slotW / 2;
    const barH = Math.max(2, (r.teaching_hours / maxHrs) * chartH);
    const y = padTop + chartH - barH;
    const color =
      r.status === "Overloaded"
        ? "#DC2626"
        : r.status === "High"
        ? "#D97706"
        : r.status === "Balanced"
        ? "#1E3A8A"
        : "#64748B";

    ctx.fillStyle = color;
    ctx.fillRect(cx - barW / 2, y, barW, barH);

    ctx.fillStyle = "#0F172A";
    ctx.font = "600 10px Inter, sans-serif";
    ctx.fillText(String(r.teaching_hours), cx, y - 5);

    ctx.fillStyle = "#475569";
    ctx.font = "10px Inter, sans-serif";
    const shortName = r.faculty_name.split(" ").slice(-1)[0].slice(0, 9);
    ctx.fillText(shortName, cx, h - 18);
  });
}

function renderRoomAnalyticsSection() {
  const data = STATE.analyticsData;
  const tbody = document.getElementById("roomAnalyticsTbody");
  if (!data || !tbody) return;

  const ra = data.room_analytics;
  const rooms = ra.rooms || [];

  if (rooms.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" class="muted-text" style="text-align:center;">No classrooms match the selected filter.</td></tr>`;
  } else {
    tbody.innerHTML = rooms
      .map(
        (r, idx) => `
        <tr>
          <td>#${idx + 1}</td>
          <td><strong>${escapeHtml(r.room_name)}</strong> (${escapeHtml(r.room_id)})</td>
          <td>${r.capacity} seats</td>
          <td>${r.occupied_slots}</td>
          <td>${r.available_slots}</td>
          <td>
            <div class="util-bar-wrap">
              <div class="util-bar-track"><div class="util-bar-fill" style="width:${Math.min(100, r.utilization_pct)}%"></div></div>
              <strong>${r.utilization_pct}%</strong>
            </div>
          </td>
        </tr>
      `
      )
      .join("");
  }

  renderRoomUtilBarChart(rooms);
  renderRoomSlotsDoughnutChart(ra.occupied_slots_total, ra.available_slots_total, ra.overall_utilization_pct);
}

function renderRoomUtilBarChart(rooms) {
  const canvas = document.getElementById("roomUtilBarChart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (!rooms || rooms.length === 0) {
    drawEmptyCanvasMessage(ctx, w, h, "No classroom data available.");
    return;
  }

  const display = rooms.slice(0, 10);
  const padLeft = 40;
  const padRight = 16;
  const padTop = 22;
  const padBottom = 42;
  const chartW = w - padLeft - padRight;
  const chartH = h - padTop - padBottom;

  ctx.strokeStyle = "#E2E8F0";
  ctx.fillStyle = "#64748B";
  ctx.font = "11px Inter, sans-serif";
  ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const val = 100 - i * 25;
    const y = padTop + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(padLeft, y);
    ctx.lineTo(w - padRight, y);
    ctx.stroke();
    ctx.fillText(`${val}%`, padLeft - 6, y + 4);
  }

  const slotW = chartW / display.length;
  const barW = Math.min(38, slotW * 0.6);
  ctx.textAlign = "center";

  display.forEach((r, idx) => {
    const cx = padLeft + slotW * idx + slotW / 2;
    const barH = Math.max(2, (Math.min(100, r.utilization_pct) / 100) * chartH);
    const y = padTop + chartH - barH;
    ctx.fillStyle = r.is_lab ? "#6D28D9" : "#1E3A8A";
    ctx.fillRect(cx - barW / 2, y, barW, barH);

    ctx.fillStyle = "#0F172A";
    ctx.font = "600 10px Inter, sans-serif";
    ctx.fillText(`${r.utilization_pct}%`, cx, y - 5);

    ctx.fillStyle = "#475569";
    ctx.font = "10px Inter, sans-serif";
    ctx.fillText(r.room_id.slice(0, 8), cx, h - 14);
  });
}

function renderRoomSlotsDoughnutChart(occupied, available, utilPct) {
  const canvas = document.getElementById("roomSlotsDoughnutChart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  const total = occupied + available;
  if (total <= 0) {
    drawEmptyCanvasMessage(ctx, w, h, "No room slots available for this filter.");
    return;
  }

  const cx = w * 0.36;
  const cy = h * 0.5;
  const radius = Math.min(w * 0.25, h * 0.38);
  const innerRadius = radius * 0.6;
  const occAngle = (occupied / total) * Math.PI * 2;
  const start = -Math.PI / 2;

  // Occupied arc
  ctx.beginPath();
  ctx.arc(cx, cy, radius, start, start + occAngle);
  ctx.arc(cx, cy, innerRadius, start + occAngle, start, true);
  ctx.closePath();
  ctx.fillStyle = "#1E3A8A";
  ctx.fill();

  // Available arc
  ctx.beginPath();
  ctx.arc(cx, cy, radius, start + occAngle, start + Math.PI * 2);
  ctx.arc(cx, cy, innerRadius, start + Math.PI * 2, start + occAngle, true);
  ctx.closePath();
  ctx.fillStyle = "#CBD5E1";
  ctx.fill();

  // Center text
  ctx.fillStyle = "#0F172A";
  ctx.font = "700 18px Inter, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(`${utilPct}%`, cx, cy + 4);
  ctx.fillStyle = "#64748B";
  ctx.font = "11px Inter, sans-serif";
  ctx.fillText("Occupied", cx, cy + 20);

  // Right-side legend
  const lx = w * 0.65;
  ctx.textAlign = "left";
  ctx.fillStyle = "#1E3A8A";
  ctx.fillRect(lx, cy - 26, 12, 12);
  ctx.fillStyle = "#0F172A";
  ctx.font = "600 12px Inter, sans-serif";
  ctx.fillText(`Occupied: ${occupied}`, lx + 18, cy - 16);

  ctx.fillStyle = "#CBD5E1";
  ctx.fillRect(lx, cy + 4, 12, 12);
  ctx.fillStyle = "#0F172A";
  ctx.fillText(`Available: ${available}`, lx + 18, cy + 14);
}

function renderConflictAnalyticsSection() {
  const data = STATE.analyticsData;
  const tbody = document.getElementById("conflictAnalyticsTbody");
  const badge = document.getElementById("conflictSectionBadge");
  if (!data || !tbody) return;

  const ca = data.conflict_analytics;
  if (badge) {
    badge.className = ca.total_hard_violations === 0 ? "status-badge is-success" : "status-badge is-danger";
    badge.textContent = `${ca.total_hard_violations} hard violation(s)`;
  }

  if (!ca.details || ca.details.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" class="muted-text" style="text-align:center;color:var(--success-text);">No hard scheduling conflicts detected in the active timetable.</td></tr>`;
  } else {
    tbody.innerHTML = ca.details
      .map(
        (c) => `
        <tr>
          <td><span class="status-badge is-danger">${escapeHtml(c.category)}</span></td>
          <td>${escapeHtml(c.course)}</td>
          <td>${escapeHtml(c.faculty)}</td>
          <td>${escapeHtml(c.classroom)}</td>
          <td>${escapeHtml(c.day)}</td>
        </tr>
      `
      )
      .join("");
  }

  renderConflictDistributionChart(ca.categories || {});
}

function renderConflictDistributionChart(categories) {
  const canvas = document.getElementById("conflictDistributionChart");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  const labels = ["Faculty", "Room", "Cohort", "Capacity", "Avail.", "Invalid"];
  const keys = [
    "Faculty Double-Booking",
    "Classroom Double-Booking",
    "Cohort Overlapping",
    "Room Capacity Violations",
    "Faculty Availability Violations",
    "Invalid Assignments"
  ];
  const vals = keys.map((k) => categories[k] || 0);
  const maxVal = Math.max(...vals, 4);

  const padLeft = 36;
  const padRight = 16;
  const padTop = 24;
  const padBottom = 40;
  const chartW = w - padLeft - padRight;
  const chartH = h - padTop - padBottom;

  ctx.strokeStyle = "#E2E8F0";
  ctx.fillStyle = "#64748B";
  ctx.font = "11px Inter, sans-serif";
  ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const v = Math.round((maxVal / 4) * (4 - i));
    const y = padTop + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(padLeft, y);
    ctx.lineTo(w - padRight, y);
    ctx.stroke();
    ctx.fillText(String(v), padLeft - 6, y + 4);
  }

  const slotW = chartW / labels.length;
  const barW = Math.min(42, slotW * 0.55);
  ctx.textAlign = "center";

  labels.forEach((lbl, idx) => {
    const cx = padLeft + slotW * idx + slotW / 2;
    const val = vals[idx];
    const barH = val > 0 ? Math.max(4, (val / maxVal) * chartH) : 2;
    const y = padTop + chartH - barH;
    ctx.fillStyle = val > 0 ? "#DC2626" : "#16A34A";
    ctx.fillRect(cx - barW / 2, y, barW, barH);

    ctx.fillStyle = "#0F172A";
    ctx.font = "600 11px Inter, sans-serif";
    ctx.fillText(String(val), cx, y - 5);

    ctx.fillStyle = "#475569";
    ctx.font = "10px Inter, sans-serif";
    ctx.fillText(lbl, cx, h - 14);
  });
}

function renderOptimizationPerformanceSection() {
  const data = STATE.analyticsData;
  const tbody = document.getElementById("analyticsGreedyVsGaTbody");
  if (!data || !tbody) return;

  const opt = data.optimization_performance || {};
  const gvg = opt.greedy_vs_ga || {};

  setText(
    "optPerfSubtitle",
    `Active: ${opt.algorithm || "N/A"} | Current Fitness: ${opt.current_fitness ?? "--"} | Initial: ${opt.initial_fitness ?? "--"} | Best: ${opt.best_fitness ?? "--"} | Runtime: ${opt.execution_time_ms !== null && opt.execution_time_ms !== undefined ? opt.execution_time_ms.toFixed(1) + " ms" : "--"}`
  );

  if (!gvg.available || !gvg.comparison || gvg.comparison.length === 0) {
    tbody.innerHTML = `<tr><td colspan="3" class="muted-text" style="text-align:center;">Benchmark results unavailable. Click "Run GA Comparison" to generate actual measurements.</td></tr>`;
  } else {
    tbody.innerHTML = gvg.comparison
      .map(
        (r) => `
        <tr>
          <td>${escapeHtml(r.metric)}</td>
          <td>${escapeHtml(r.greedy)}</td>
          <td class="strong-cell">${escapeHtml(r.genetic)}</td>
        </tr>
      `
      )
      .join("");
  }

  // Greedy vs GA Comparison Chart (Chart.js)
  if (gvg.available && gvg.greedy && gvg.ga_summary) {
    const used = renderChartJs("analyticsCompareChart", {
      type: "bar",
      data: {
        labels: ["Fitness Score", "Soft Penalties", "Hard Violations"],
        datasets: [
          {
            label: "Greedy Algorithm",
            data: [gvg.greedy.fitness_score, gvg.greedy.soft_penalties, gvg.greedy.hard_violations],
            backgroundColor: "#64748B",
            borderRadius: 4
          },
          {
            label: "Genetic Algorithm",
            data: [gvg.ga_summary.mean_fitness, gvg.ga_summary.avg_soft_penalties, gvg.ga_summary.avg_hard_violations],
            backgroundColor: "#1E3A8A",
            borderRadius: 4
          }
        ]
      },
      options: {
        responsive: true,
        plugins: { legend: { position: "top" } },
        scales: { y: { beginAtZero: true } }
      }
    });
    if (!used) {
      const c = document.getElementById("analyticsCompareChart");
      if (c) drawEmptyCanvasMessage(c.getContext("2d"), c.width, c.height, `Greedy: ${gvg.greedy.fitness_score} vs GA: ${gvg.ga_summary.mean_fitness}`);
    }
  } else {
    const c = document.getElementById("analyticsCompareChart");
    if (c) drawEmptyCanvasMessage(c.getContext("2d"), c.width, c.height, "Run an optimization experiment to view Greedy vs GA comparison.");
  }

  // GA Convergence Line Chart (Chart.js)
  const history = opt.convergence_history || [];
  if (history.length > 0) {
    const used = renderChartJs("analyticsConvergenceChart", {
      type: "line",
      data: {
        labels: history.map((h) => `Gen ${h.generation}`),
        datasets: [
          {
            label: "Best Fitness",
            data: history.map((h) => h.best_fitness),
            borderColor: "#1E3A8A",
            backgroundColor: "rgba(30, 58, 138, 0.1)",
            tension: 0.25,
            fill: true
          },
          {
            label: "Population Avg",
            data: history.map((h) => h.avg_fitness ?? h.best_fitness),
            borderColor: "#94A3B8",
            borderDash: [4, 4],
            tension: 0.25,
            fill: false
          }
        ]
      },
      options: {
        responsive: true,
        plugins: { legend: { position: "top" } },
        scales: { y: { beginAtZero: true, max: 1000 } }
      }
    });
    if (!used) {
      const c = document.getElementById("analyticsConvergenceChart");
      if (c) drawEmptyCanvasMessage(c.getContext("2d"), c.width, c.height, `Converged across ${history.length} checkpoints`);
    }
  } else {
    const c = document.getElementById("analyticsConvergenceChart");
    if (c) drawEmptyCanvasMessage(c.getContext("2d"), c.width, c.height, "Run Genetic Algorithm to inspect generational convergence.");
  }
}

function renderUnscheduledAnalyticsSection() {
  const data = STATE.analyticsData;
  const tbody = document.getElementById("unscheduledAnalyticsTbody");
  if (!data || !tbody) return;

  const ua = data.unscheduled_analytics || { total_unscheduled_sessions: 0, total_scheduled_sessions: 0, courses: [] };
  const q = STATE.analyticsFilters.unschedSearch;
  const filtered = (ua.courses || []).filter(
    (u) => !q || u.course_id.toLowerCase().includes(q) || u.course_name.toLowerCase().includes(q)
  );

  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" class="muted-text" style="text-align:center;color:var(--success-text);">Every required course session is successfully scheduled.</td></tr>`;
  } else {
    tbody.innerHTML = filtered
      .map(
        (u) => `
        <tr>
          <td><strong>${escapeHtml(u.course_id)}</strong> — ${escapeHtml(u.course_name)}</td>
          <td>${escapeHtml(u.faculty_name)}</td>
          <td>${u.required_capacity} seats</td>
          <td><span class="status-badge is-danger">${u.missing_sessions} / ${u.required_sessions}</span></td>
          <td>${escapeHtml(u.reasons.join("; "))}</td>
        </tr>
      `
      )
      .join("");
  }

  const used = renderChartJs("unscheduledChart", {
    type: "doughnut",
    data: {
      labels: ["Scheduled Sessions", "Unscheduled Sessions"],
      datasets: [
        {
          data: [ua.total_scheduled_sessions, ua.total_unscheduled_sessions],
          backgroundColor: ["#16A34A", "#DC2626"],
          borderWidth: 0
        }
      ]
    },
    options: {
      responsive: true,
      cutout: "62%",
      plugins: { legend: { position: "bottom" } }
    }
  });
  if (!used) {
    const c = document.getElementById("unscheduledChart");
    if (c) drawEmptyCanvasMessage(c.getContext("2d"), c.width, c.height, `Scheduled: ${ua.total_scheduled_sessions} | Unscheduled: ${ua.total_unscheduled_sessions}`);
  }
}

// ---------------------------------------------------------------------------
// AI-Powered Timetable Assistant Chatbot Controller
// ---------------------------------------------------------------------------

const ASSISTANT_HISTORY = [];
const ASSISTANT_SESSION_ID = (() => {
  try {
    let sid = sessionStorage.getItem("unioptima_assistant_sid");
    if (!sid) {
      sid = `sess_${Math.random().toString(36).slice(2, 10)}`;
      sessionStorage.setItem("unioptima_assistant_sid", sid);
    }
    return sid;
  } catch {
    return "default_session";
  }
})();

function initAssistantChat() {
  const fab = document.getElementById("assistantFabBtn");
  const clearBtn = document.getElementById("clearAssistantBtn");
  const form = document.getElementById("assistantForm");
  const input = document.getElementById("assistantInput");

  fab?.addEventListener("click", () => switchView("assistant"));
  clearBtn?.addEventListener("click", async () => {
    try {
      await fetch(`${API_BASE}/api/assistant/reset?session_id=${encodeURIComponent(ASSISTANT_SESSION_ID)}`, {
        method: "POST"
      });
    } catch {
      // ignore network error on reset
    }
    resetAssistantConversation();
  });

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = input?.value.trim();
    if (!text) return;
    input.value = "";
    await sendAssistantMessage(text);
  });

  if (ASSISTANT_HISTORY.length === 0) {
    resetAssistantConversation();
  }
}

function resetAssistantConversation() {
  ASSISTANT_HISTORY.length = 0;
  const box = document.getElementById("assistantMessages");
  if (box) box.innerHTML = "";

  appendChatMessage(
    "assistant",
    "Hello! I am the **Galgotias University Timetable AI Assistant**.\nAsk in English, Hindi, or Hinglish about schedules, free classrooms, conflicts, workload, or rescheduling.",
    "Now"
  );
  renderAssistantSuggestions([
    "Show scheduling summary",
    "Are there any scheduling conflicts?",
    "Monday 10:00 ko kaun sa room khali hai?",
    "Suggest a free slot to reschedule CS201"
  ]);
}

function formatAssistantText(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>");
}

function appendChatMessage(role, text, timestamp = "", extras = null) {
  const box = document.getElementById("assistantMessages");
  if (!box) return;

  ASSISTANT_HISTORY.push({ role, text, timestamp });
  const bubble = document.createElement("div");
  bubble.className = `chat-bubble ${role === "user" ? "is-user" : "is-assistant"}`;

  let html = `${role === "assistant" ? formatAssistantText(text) : escapeHtml(text)}`;

  if (extras?.table && extras.table.columns && extras.table.rows?.length) {
    html += `
      <div class="chat-table-wrap">
        <table class="chat-table">
          <thead><tr>${extras.table.columns.map((c) => `<th>${escapeHtml(c)}</th>`).join("")}</tr></thead>
          <tbody>${extras.table.rows.map((r) => `<tr>${r.map((cell) => `<td>${escapeHtml(cell)}</td>`).join("")}</tr>`).join("")}</tbody>
        </table>
      </div>`;
  }

  if (extras?.slot_cards && extras.slot_cards.length > 0) {
    html += `<div class="chat-slot-cards">${extras.slot_cards
      .slice(0, 3)
      .map(
        (s) => `
        <div class="chat-slot-card">
          <strong>${escapeHtml(s.day)} ${escapeHtml(s.time)}</strong> &bull; ${escapeHtml(s.room_name)} (${escapeHtml(s.room_id)})<br>
          <span style="color:var(--text-secondary);">${escapeHtml(s.reason || "0 hard conflicts")}</span>
        </div>`
      )
      .join("")}</div>`;
  }

  if (extras?.pending_action) {
    const pid = escapeHtml(extras.pending_action.proposal_id);
    html += `
      <div class="chat-confirm-bar" data-proposal-id="${pid}">
        <button type="button" class="btn btn-primary btn-xs js-confirm-proposal" data-action="confirm" data-proposal-id="${pid}">Confirm Change</button>
        <button type="button" class="btn btn-outline btn-xs js-confirm-proposal" data-action="cancel" data-proposal-id="${pid}">Cancel</button>
      </div>`;
  }

  if (extras?.diagnostics) {
    const d = extras.diagnostics;
    html += `
      <details class="chat-diag">
        <summary>Diagnostics (${escapeHtml(d.detected_intent)} • ${d.response_time_ms} ms)</summary>
        <div class="chat-diag-body">
          <span><strong>Function:</strong> ${escapeHtml(d.selected_function || "none")}</span>
          <span><strong>Entities:</strong> ${escapeHtml(JSON.stringify(d.extracted_entities || {}))}</span>
          <span><strong>DB Summary:</strong> ${escapeHtml(d.db_summary || "")}</span>
          <span><strong>Provider:</strong> ${escapeHtml(d.ai_provider_status || "local_nlu")}</span>
          <span><strong>Validation:</strong> ${escapeHtml(d.constraint_validation || "n/a")}</span>
          ${d.fallback_reason ? `<span><strong>Fallback:</strong> ${escapeHtml(d.fallback_reason)}</span>` : ""}
        </div>
      </details>`;
  }

  if (timestamp) {
    html += `<span class="chat-meta">${escapeHtml(timestamp)}</span>`;
  }

  bubble.innerHTML = html;

  bubble.querySelectorAll(".js-confirm-proposal").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const action = btn.dataset.action;
      const proposalId = btn.dataset.proposalId;
      bubble.querySelectorAll(".js-confirm-proposal").forEach((b) => (b.disabled = true));
      await handleAssistantProposal(proposalId, action);
    });
  });

  box.appendChild(bubble);
  box.scrollTop = box.scrollHeight;
}

async function handleAssistantProposal(proposalId, action) {
  const nowStr = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  try {
    const res = await apiFetchJson("/api/assistant/confirm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: ASSISTANT_SESSION_ID,
        proposal_id: proposalId,
        action,
        user_role: "admin"
      })
    });
    appendChatMessage("assistant", res.message || "Action completed.", nowStr);
    if (res.modified) {
      await Promise.all([refreshDashboardStats(), fetchFilteredTimetable(), fetchAnalytics()]);
    }
  } catch (err) {
    appendChatMessage("assistant", `Could not apply change: ${err.message}`, nowStr);
  }
}

function renderAssistantSuggestions(prompts) {
  const container = document.getElementById("assistantSuggestions");
  if (!container) return;
  container.innerHTML = "";
  (prompts || []).slice(0, 4).forEach((prompt) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "suggestion-chip";
    btn.textContent = prompt;
    btn.addEventListener("click", () => sendAssistantMessage(prompt));
    container.appendChild(btn);
  });
}

async function sendAssistantMessage(message) {
  const typing = document.getElementById("assistantTyping");
  const sendBtn = document.getElementById("assistantSendBtn");
  const nowStr = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

  appendChatMessage("user", message, nowStr);
  typing?.classList.remove("hidden");
  if (sendBtn) sendBtn.disabled = true;

  try {
    const res = await apiFetchJson("/api/assistant/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        dataset_name: STATE.activeDatasetName,
        session_id: ASSISTANT_SESSION_ID,
        user_role: "admin"
      })
    });
    appendChatMessage("assistant", res.reply || "No response received.", res.timestamp || nowStr, {
      table: res.table,
      slot_cards: res.slot_cards,
      pending_action: res.pending_action,
      diagnostics: res.diagnostics
    });
    if (Array.isArray(res.suggested_prompts) && res.suggested_prompts.length > 0) {
      renderAssistantSuggestions(res.suggested_prompts);
    }
  } catch (err) {
    console.error("Assistant chat error:", err);
    appendChatMessage(
      "assistant",
      `I could not reach the backend assistant (${err.message}). Please ensure the FastAPI server is running.`,
      nowStr
    );
  } finally {
    typing?.classList.add("hidden");
    if (sendBtn) sendBtn.disabled = false;
  }
}
