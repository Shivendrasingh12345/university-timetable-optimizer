/**
 * UniOptima Frontend Controller (Vanilla JavaScript)
 * Connects directly to the FastAPI backend without any hardcoded metrics.
 */

const API_BASE =
  window.location.port === "8000" || window.location.pathname.startsWith("/static")
    ? window.location.origin
    : "http://127.0.0.1:8000";

const STATE = {
  activeView: "home",
  activeDatasetName: "default",
  dataset: null,
  lookups: {
    faculty: new Map(),
    rooms: new Map(),
    cohorts: new Map()
  },
  activeAlgorithm: null,
  activeSchedule: [],
  activeMetrics: null,
  activeViolations: [],
  lastGreedyResult: null,
  lastGaResult: null,
  comparisonSummary: null,
  activeDatasetSubtab: "courses",
  filters: {
    cohort: "ALL",
    faculty: "ALL",
    room: "ALL"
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
// UI Initialization & Navigation
// ---------------------------------------------------------------------------

function initUI() {
  // Navigation links
  document.querySelectorAll(".nav-link").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.getElementById("brandHomeLink")?.addEventListener("click", (e) => {
    e.preventDefault();
    switchView("home");
  });

  // Alert banner dismiss
  document.getElementById("dismissAlertBtn")?.addEventListener("click", hideAlertBanner);

  // Dataset selectors (Home + Dataset page)
  document.getElementById("homeDatasetSelect")?.addEventListener("change", (e) => {
    switchDataset(e.target.value);
  });
  document.getElementById("datasetPageSelect")?.addEventListener("change", (e) => {
    switchDataset(e.target.value);
  });

  // Home page primary actions
  document.getElementById("homeRunGreedyBtn")?.addEventListener("click", () => {
    runGreedyBaseline({ navigateToTimetable: true });
  });
  document.getElementById("homeRunGaBtn")?.addEventListener("click", () => {
    runGeneticOptimizer({ navigateToTimetable: true });
  });
  document.getElementById("homeViewTimetableBtn")?.addEventListener("click", async () => {
    if (!STATE.activeSchedule || STATE.activeSchedule.length === 0) {
      await runGreedyBaseline({ navigateToTimetable: true });
    } else {
      switchView("timetable");
    }
  });

  // Timetable page actions & filters
  document.getElementById("ttRunGreedyBtn")?.addEventListener("click", () => {
    runGreedyBaseline({ navigateToTimetable: false });
  });
  document.getElementById("ttRunGaBtn")?.addEventListener("click", () => {
    runGeneticOptimizer({ navigateToTimetable: false });
  });
  document.getElementById("exportCsvBtn")?.addEventListener("click", exportScheduleCsv);

  document.getElementById("cohortFilter")?.addEventListener("change", (e) => {
    STATE.filters.cohort = e.target.value;
    renderTimetable();
  });
  document.getElementById("facultyFilter")?.addEventListener("change", (e) => {
    STATE.filters.faculty = e.target.value;
    renderTimetable();
  });
  document.getElementById("roomFilter")?.addEventListener("change", (e) => {
    STATE.filters.room = e.target.value;
    renderTimetable();
  });
  document.getElementById("resetFiltersBtn")?.addEventListener("click", resetFilters);

  // Optimization Results actions & GA settings
  document.getElementById("runCompareBtn")?.addEventListener("click", runComparison);
  document.getElementById("toggleGaSettingsBtn")?.addEventListener("click", () => {
    document.getElementById("gaSettingsPanel")?.classList.toggle("hidden");
  });
  document.getElementById("applyGaRunBtn")?.addEventListener("click", () => {
    runGeneticOptimizer({ navigateToTimetable: false });
  });

  bindSlider("popSizeInput", "popSizeVal", (v) => {
    STATE.gaParams.population_size = parseInt(v, 10);
  });
  bindSlider("gensInput", "gensVal", (v) => {
    STATE.gaParams.generations = parseInt(v, 10);
  });
  bindSlider("mutRateInput", "mutRateVal", (v) => {
    STATE.gaParams.mutation_rate = parseFloat(v);
  });
  bindSlider("crossRateInput", "crossRateVal", (v) => {
    STATE.gaParams.crossover_rate = parseFloat(v);
  });

  const seedInput = document.getElementById("seedInput");
  if (seedInput) {
    seedInput.addEventListener("input", () => {
      const val = seedInput.value.trim();
      STATE.gaParams.seed = val === "" ? null : parseInt(val, 10);
    });
  }

  // Dataset upload & preview sub-tabs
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

function switchView(viewName) {
  STATE.activeView = viewName;

  document.querySelectorAll(".nav-link").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });

  document.querySelectorAll(".page-view").forEach((section) => {
    section.classList.toggle("active", section.id === `view-${viewName}`);
  });

  if (viewName === "results") {
    renderComparisonSection();
    renderCharts();
  }

  window.scrollTo({ top: 0, behavior: "instant" });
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

function showLoading(message = "Working...") {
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

function showAlertBanner(message, isInfo = false) {
  const banner = document.getElementById("apiAlertBanner");
  const text = document.getElementById("apiAlertText");
  if (banner && text) {
    text.textContent = message;
    banner.classList.toggle("is-info", isInfo);
    banner.classList.remove("hidden");
  }
}

function hideAlertBanner() {
  document.getElementById("apiAlertBanner")?.classList.add("hidden");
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
// API Calls
// ---------------------------------------------------------------------------

async function loadInitialData() {
  showLoading("Loading university dataset...");
  try {
    const res = await fetch(`${API_BASE}/api/data`);
    if (!res.ok) throw new Error(`HTTP ${res.status}: Unable to load dataset.`);
    const data = await res.json();
    applyLoadedDataset(data);
    hideAlertBanner();

    // Generate an initial Greedy timetable quietly so Timetable & Results are ready
    await runGreedyBaseline({ navigateToTimetable: false, silent: true });
  } catch (err) {
    console.error("Initial load error:", err);
    showAlertBanner("Could not connect to the FastAPI backend on http://127.0.0.1:8000.");
  } finally {
    hideLoading();
  }
}

async function switchDataset(datasetName) {
  showLoading(`Loading ${datasetName} dataset...`);
  try {
    const res = await fetch(`${API_BASE}/api/datasets/select`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dataset_name: datasetName })
    });
    const payload = await res.json();
    if (!res.ok) {
      const msg = payload?.detail?.message || payload?.detail || "Failed to switch dataset.";
      throw new Error(msg);
    }

    // Clear previous comparison results since dataset changed
    STATE.lastGreedyResult = null;
    STATE.lastGaResult = null;
    STATE.comparisonSummary = null;

    applyLoadedDataset(payload);
    hideAlertBanner();
    await runGreedyBaseline({ navigateToTimetable: false, silent: true });
  } catch (err) {
    console.error("Dataset switch error:", err);
    showAlertBanner(err.message);
    syncDatasetSelects(STATE.activeDatasetName);
  } finally {
    hideLoading();
  }
}

async function handleDatasetUpload(e) {
  e.preventDefault();
  const feedback = document.getElementById("uploadValidationFeedback");
  const formData = new FormData(e.target);

  showLoading("Validating and loading CSV files...");
  try {
    const res = await fetch(`${API_BASE}/api/datasets/upload`, {
      method: "POST",
      body: formData
    });
    const payload = await res.json();

    if (!res.ok) {
      const errs = payload?.detail?.errors || [payload?.detail || "Dataset validation failed."];
      if (feedback) {
        feedback.className = "upload-feedback is-error";
        feedback.innerHTML = `<strong>Validation failed:</strong><br>${errs.map(escapeHtml).join("<br>")}`;
      }
      return;
    }

    if (feedback) {
      feedback.className = "upload-feedback is-ok";
      feedback.textContent = `Dataset validated and loaded (${payload.courses_count} courses, ${payload.total_required_sessions} weekly sessions).`;
    }

    ensureCustomOptionExists();
    STATE.lastGreedyResult = null;
    STATE.lastGaResult = null;
    STATE.comparisonSummary = null;

    applyLoadedDataset(payload);
    await runGreedyBaseline({ navigateToTimetable: false, silent: true });
  } catch (err) {
    if (feedback) {
      feedback.className = "upload-feedback is-error";
      feedback.textContent = `Upload error: ${err.message}`;
    }
  } finally {
    hideLoading();
  }
}

async function runGreedyBaseline({ navigateToTimetable = false, silent = false } = {}) {
  if (!silent) showLoading("Generating timetable (Greedy Algorithm)...");
  try {
    const res = await fetch(`${API_BASE}/api/schedule/baseline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sort_strategy: "degree",
        dataset_name: STATE.activeDatasetName
      })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data?.detail?.message || "Greedy scheduling failed.");

    STATE.lastGreedyResult = data;
    hideAlertBanner();
    applyScheduleResult(data);

    if (navigateToTimetable) {
      switchView("timetable");
    }
  } catch (err) {
    console.error("Greedy baseline error:", err);
    showAlertBanner(err.message || "Error generating Greedy timetable.");
  } finally {
    if (!silent) hideLoading();
  }
}

async function runGeneticOptimizer({ navigateToTimetable = false } = {}) {
  showLoading("Optimizing timetable (Genetic Algorithm)...");
  try {
    const body = { ...STATE.gaParams, dataset_name: STATE.activeDatasetName };
    const res = await fetch(`${API_BASE}/api/schedule/genetic`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data?.detail?.message || "Genetic Algorithm optimization failed.");

    STATE.lastGaResult = data;
    hideAlertBanner();
    applyScheduleResult(data);

    if (navigateToTimetable) {
      switchView("timetable");
    }
  } catch (err) {
    console.error("Genetic Algorithm error:", err);
    showAlertBanner(err.message || "Error running Genetic Algorithm.");
  } finally {
    hideLoading();
  }
}

async function runComparison() {
  showLoading("Comparing Greedy vs Genetic Algorithm...");
  try {
    const body = { ...STATE.gaParams, dataset_name: STATE.activeDatasetName };
    const res = await fetch(`${API_BASE}/api/schedule/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data?.detail?.message || "Algorithm comparison failed.");

    STATE.lastGreedyResult = data.baseline;
    STATE.lastGaResult = data.genetic;
    STATE.comparisonSummary = data.summary || null;

    // Make the optimized GA schedule active so Timetable and Results stay consistent
    applyScheduleResult(data.genetic);
    renderComparisonSection();
    renderCharts();
    hideAlertBanner();
  } catch (err) {
    console.error("Comparison error:", err);
    showAlertBanner(err.message || "Comparison failed.");
  } finally {
    hideLoading();
  }
}

function exportScheduleCsv() {
  window.open(`${API_BASE}/api/export/csv`, "_blank");
}

// ---------------------------------------------------------------------------
// Dataset State & Rendering
// ---------------------------------------------------------------------------

function applyLoadedDataset(data) {
  STATE.dataset = data;
  STATE.activeDatasetName = data.dataset_name || "default";
  STATE.filters = { cohort: "ALL", faculty: "ALL", room: "ALL" };

  // Build readable lookup maps for timetable cards
  STATE.lookups.faculty = new Map(data.faculty.map((f) => [f.faculty_id, f]));
  STATE.lookups.rooms = new Map(data.rooms.map((r) => [r.room_id, r]));
  STATE.lookups.cohorts = new Map(data.cohorts.map((c) => [c.cohort_id, c]));

  if (STATE.activeDatasetName === "custom") {
    ensureCustomOptionExists();
  }
  syncDatasetSelects(STATE.activeDatasetName);

  // Update Home summary
  setText("homeStatCourses", data.courses_count);
  setText("homeStatFaculty", data.faculty_count);
  setText("homeStatRooms", data.rooms_count);
  setText("homeStatCohorts", data.cohorts_count);

  // Update Dataset & Validation page
  updateDatasetValidationStatus(data);
  setText("dsCoursesCount", data.courses_count);
  setText("dsRoomsCount", data.rooms_count);
  setText("dsFacultyCount", data.faculty_count);
  setText("dsCohortsCount", data.cohorts_count);
  setText("dsSlotsCount", data.timeslots_count);

  populateFilterSelects(data);
  renderDatasetTable(STATE.activeDatasetSubtab);
  renderComparisonSection();
  renderCharts();
}

function ensureCustomOptionExists() {
  ["homeDatasetSelect", "datasetPageSelect"].forEach((id) => {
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
  ["homeDatasetSelect", "datasetPageSelect"].forEach((id) => {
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

  if (category === "courses") {
    thead.innerHTML = `<tr><th>Code</th><th>Course Name</th><th>Cohort</th><th>Faculty</th><th>Credits</th><th>Lab Required</th></tr>`;
    tbody.innerHTML = STATE.dataset.courses
      .map((c) => {
        const fac = STATE.lookups.faculty.get(c.faculty_id);
        const coh = STATE.lookups.cohorts.get(c.cohort_id);
        return `
          <tr>
            <td><strong>${escapeHtml(c.course_id)}</strong></td>
            <td>${escapeHtml(c.course_name)}</td>
            <td>${escapeHtml(coh ? coh.cohort_name : c.cohort_id)}</td>
            <td>${escapeHtml(fac ? fac.name : c.faculty_id)}</td>
            <td>${c.credits}</td>
            <td>${c.requires_lab ? "Yes" : "No"}</td>
          </tr>
        `;
      })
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
        </tr>
      `
      )
      .join("");
  } else if (category === "faculty") {
    thead.innerHTML = `<tr><th>Faculty ID</th><th>Name</th><th>Department</th><th>Max Hours / Week</th><th>Available Days</th></tr>`;
    tbody.innerHTML = STATE.dataset.faculty
      .map(
        (f) => `
        <tr>
          <td><strong>${escapeHtml(f.faculty_id)}</strong></td>
          <td>${escapeHtml(f.name)}</td>
          <td>${escapeHtml(f.department)}</td>
          <td>${f.max_hours_per_week} hrs</td>
          <td>${escapeHtml(f.available_days.join(", "))}</td>
        </tr>
      `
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
        </tr>
      `
      )
      .join("");
  } else if (category === "timeslots") {
    thead.innerHTML = `<tr><th>Timeslot ID</th><th>Day</th><th>Start Time</th><th>End Time</th><th>Period</th></tr>`;
    tbody.innerHTML = STATE.dataset.timeslots
      .map(
        (t) => `
        <tr>
          <td><strong>${escapeHtml(t.timeslot_id)}</strong></td>
          <td>${escapeHtml(t.day)}</td>
          <td>${escapeHtml(t.start_time)}</td>
          <td>${escapeHtml(t.end_time)}</td>
          <td>${t.slot_index + 1}</td>
        </tr>
      `
      )
      .join("");
  }
}

// ---------------------------------------------------------------------------
// Schedule & Timetable Rendering
// ---------------------------------------------------------------------------

function applyScheduleResult(data) {
  STATE.activeAlgorithm = data.algorithm;
  STATE.activeSchedule = data.assignments || [];
  STATE.activeMetrics = data.metrics;
  STATE.activeViolations = data.violations || [];

  renderTimetable();
  renderResultsMetrics();
  renderComparisonSection();
  renderCharts();
}

function populateFilterSelects(data) {
  const cohortSel = document.getElementById("cohortFilter");
  const facultySel = document.getElementById("facultyFilter");
  const roomSel = document.getElementById("roomFilter");

  if (cohortSel) {
    cohortSel.innerHTML = `<option value="ALL">All Cohorts</option>` +
      data.cohorts
        .map((c) => `<option value="${escapeHtml(c.cohort_id)}">${escapeHtml(c.cohort_name)}</option>`)
        .join("");
  }

  if (facultySel) {
    facultySel.innerHTML = `<option value="ALL">All Faculty</option>` +
      data.faculty
        .map((f) => `<option value="${escapeHtml(f.faculty_id)}">${escapeHtml(f.name)}</option>`)
        .join("");
  }

  if (roomSel) {
    roomSel.innerHTML = `<option value="ALL">All Rooms</option>` +
      data.rooms
        .map(
          (r) =>
            `<option value="${escapeHtml(r.room_id)}">${escapeHtml(r.room_name)} (${r.is_lab ? "Lab" : "Room"}, cap ${r.capacity})</option>`
        )
        .join("");
  }
}

function resetFilters() {
  STATE.filters = { cohort: "ALL", faculty: "ALL", room: "ALL" };
  ["cohortFilter", "facultyFilter", "roomFilter"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = "ALL";
  });
  renderTimetable();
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
  const sorted = [...slots].sort((a, b) => a.slot_index - b.slot_index);
  sorted.forEach((t) => {
    const label = `${t.start_time} - ${t.end_time}`;
    if (!seen.has(label)) {
      seen.set(label, seen.size);
    }
  });
  return Array.from(seen.entries()).map(([label, index]) => ({ label, index }));
}

function renderTimetable() {
  const tbody = document.getElementById("timetableBody");
  if (!tbody) return;

  const assignments = STATE.activeSchedule || [];
  const { cohort, faculty, room } = STATE.filters;
  const hasFilter = cohort !== "ALL" || faculty !== "ALL" || room !== "ALL";

  document.getElementById("resetFiltersBtn")?.classList.toggle("hidden", !hasFilter);

  const filtered = assignments.filter((a) => {
    if (cohort !== "ALL" && a.cohort_id !== cohort) return false;
    if (faculty !== "ALL" && a.faculty_id !== faculty) return false;
    if (room !== "ALL" && a.room_id !== room) return false;
    return true;
  });

  setText("filteredSessionsCount", `${filtered.length} ${filtered.length === 1 ? "class" : "classes"}`);

  if (STATE.activeAlgorithm && STATE.activeMetrics) {
    setText(
      "timetableSubtitle",
      `Generated with ${STATE.activeAlgorithm} on the ${formatDatasetLabel(STATE.activeDatasetName)} dataset.`
    );
    const badge = document.getElementById("ttStatusBadge");
    if (badge) {
      if (STATE.activeMetrics.hard_violations_count === 0) {
        badge.className = "status-badge is-success";
        badge.textContent = "Conflict-Free";
      } else {
        badge.className = "status-badge is-danger";
        badge.textContent = `${STATE.activeMetrics.hard_violations_count} Conflict(s)`;
      }
    }
  }

  const periods = getOrderedTimeslotPeriods();
  const periodMap = new Map(periods.map((p) => [p.label, p.index]));
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri"];

  const gridMap = {};
  filtered.forEach((a) => {
    const label = `${a.start_time} - ${a.end_time}`;
    const pIdx = periodMap.has(label) ? periodMap.get(label) : 0;
    const key = `${a.day}_${pIdx}`;
    if (!gridMap[key]) gridMap[key] = [];
    gridMap[key].push(a);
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

    days.forEach((day) => {
      const td = document.createElement("td");
      const sessions = gridMap[`${day}_${slotIdx}`] || [];

      if (sessions.length === 0) {
        td.innerHTML = `<div class="empty-slot">&mdash;</div>`;
      } else {
        const list = document.createElement("div");
        list.className = "slot-sessions";

        sessions.forEach((s) => {
          const roomObj = STATE.lookups.rooms.get(s.room_id);
          const facObj = STATE.lookups.faculty.get(s.faculty_id);
          const cohObj = STATE.lookups.cohorts.get(s.cohort_id);

          const roomText = roomObj ? `${roomObj.room_name} (${s.room_id})` : s.room_id;
          const facText = facObj ? facObj.name : s.faculty_id;
          const cohText = cohObj ? cohObj.cohort_name : s.cohort_id;

          const card = document.createElement("div");
          card.className = `class-card${s.requires_lab ? " is-lab" : ""}`;
          card.innerHTML = `
            <div class="class-card-top">
              <span class="class-code">${escapeHtml(s.course_id)}</span>
              ${s.requires_lab ? `<span class="class-type-tag">Lab</span>` : ""}
            </div>
            <div class="class-name">${escapeHtml(s.course_name)}</div>
            <div class="class-details">
              <div class="class-detail-row"><span class="class-detail-label">Room:</span><span>${escapeHtml(roomText)}</span></div>
              <div class="class-detail-row"><span class="class-detail-label">Faculty:</span><span>${escapeHtml(facText)}</span></div>
              <div class="class-detail-row"><span class="class-detail-label">Cohort:</span><span>${escapeHtml(cohText)}</span></div>
            </div>
          `;
          list.appendChild(card);
        });

        td.appendChild(list);
      }
      tr.appendChild(td);
    });

    tbody.appendChild(tr);
  });
}

// ---------------------------------------------------------------------------
// Optimization Results & Charts
// ---------------------------------------------------------------------------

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

  // Render violations list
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
          </div>
        `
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
    const winner = STATE.comparisonSummary?.winner || (ga.fitness_score >= base.fitness_score ? "Genetic Algorithm" : "Greedy Algorithm");
    if (summaryEl) {
      summaryEl.textContent =
        ga.fitness_score >= base.fitness_score
          ? `Genetic Algorithm improved fitness by +${diff} points over Greedy.`
          : `Greedy achieved a higher fitness score by ${Math.abs(Number(diff)).toFixed(2)} points on this run.`;
    }
    if (winnerBadge) {
      winnerBadge.className = "status-badge is-success";
      winnerBadge.textContent = `Higher Score: ${winner}`;
      winnerBadge.classList.remove("hidden");
    }
  } else {
    if (summaryEl) {
      summaryEl.textContent = "Click \"Compare Greedy vs Genetic Algorithm\" to evaluate both algorithms side by side.";
    }
    if (winnerBadge) {
      winnerBadge.classList.add("hidden");
    }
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

  // Grid lines & Y-axis labels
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

  // Grid & Y labels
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

    const val = Math.round(maxFit - (span / 4) * i);
    ctx.fillText(String(val), padLeft - 8, y + 4);
  }

  // X axis label
  ctx.textAlign = "center";
  ctx.fillStyle = "#64748B";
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
  for (let i = 1; i < points.length; i++) {
    ctx.lineTo(points[i].x, points[i].y);
  }
  ctx.stroke();
  ctx.setLineDash([]);
}

function drawEmptyCanvasMessage(ctx, w, h, message) {
  ctx.fillStyle = "#64748B";
  ctx.font = "13px Inter, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(message, w / 2, h / 2);
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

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
