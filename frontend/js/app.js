/**
 * UniOptima Product V2 Frontend Controller (Vanilla JavaScript)
 * SC05 M2: Multi-Objective Genetic Algorithm, Perspective Views, Conflict Reporting & Experiment Analytics
 */

const API_BASE = window.location.port === "8000" || window.location.pathname.startsWith("/static")
  ? window.location.origin
  : "http://127.0.0.1:8000";

const STATE = {
  activeTab: "timetable",
  perspectiveMode: "master", // "master" | "cohort" | "faculty" | "room"
  activeDatasetName: "default",
  dataset: null,
  activeSchedule: null,
  activeMetrics: null,
  activeViolations: [],
  comparisonData: null,
  filters: {
    cohort: "ALL",
    room: "ALL",
    faculty: "ALL"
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
  fetchDataset();
  fetchExperiments();
});

function initUI() {
  // Navigation Tabs
  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".view-panel").forEach(p => p.classList.remove("active"));

      btn.classList.add("active");
      const target = btn.dataset.view;
      STATE.activeTab = target;
      const targetPanel = document.getElementById(`${target}-view-container`);
      if (targetPanel) targetPanel.classList.add("active");

      if (target === "comparison") {
        if (STATE.comparisonData) {
          renderConvergenceChart(STATE.comparisonData.genetic.convergence_history);
        }
        fetchExperiments();
      }
    });
  });

  // Perspective Mode Pills (Master / Cohort-wise / Faculty-wise / Room-wise)
  document.querySelectorAll(".perspective-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".perspective-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      STATE.perspectiveMode = btn.dataset.mode;
      renderActiveTimetableView();
    });
  });

  // Action Buttons
  document.getElementById("runBaselineBtn")?.addEventListener("click", runGreedyBaseline);
  document.getElementById("runGeneticBtn")?.addEventListener("click", runGeneticOptimizer);
  document.getElementById("runBenchmarkBtn")?.addEventListener("click", runBenchmark);
  document.getElementById("exportCsvBtn")?.addEventListener("click", exportScheduleCsv);
  document.getElementById("toggleTuneBtn")?.addEventListener("click", toggleTuningDrawer);
  document.getElementById("refreshExperimentsBtn")?.addEventListener("click", fetchExperiments);
  document.getElementById("dismissAlertBtn")?.addEventListener("click", hideAlertBanner);

  // Dataset Selector
  document.getElementById("datasetSelect")?.addEventListener("change", (e) => {
    switchDataset(e.target.value);
  });

  // Custom CSV Upload Panel Toggle & Submit
  document.getElementById("toggleUploadCardBtn")?.addEventListener("click", () => {
    document.getElementById("uploadCsvPanel")?.classList.toggle("hidden");
  });
  document.getElementById("datasetUploadForm")?.addEventListener("submit", handleDatasetUpload);

  // Filters
  document.getElementById("cohortFilter")?.addEventListener("change", (e) => {
    STATE.filters.cohort = e.target.value;
    renderActiveTimetableView();
  });
  document.getElementById("roomFilter")?.addEventListener("change", (e) => {
    STATE.filters.room = e.target.value;
    renderActiveTimetableView();
  });
  document.getElementById("facultyFilter")?.addEventListener("change", (e) => {
    STATE.filters.faculty = e.target.value;
    renderActiveTimetableView();
  });

  // GA Tuning Inputs
  bindSlider("popSizeInput", "popSizeVal", (v) => STATE.gaParams.population_size = parseInt(v, 10));
  bindSlider("gensInput", "gensVal", (v) => STATE.gaParams.generations = parseInt(v, 10));
  bindSlider("mutRateInput", "mutRateVal", (v) => STATE.gaParams.mutation_rate = parseFloat(v));
  bindSlider("crossRateInput", "crossRateVal", (v) => STATE.gaParams.crossover_rate = parseFloat(v));

  const seedInput = document.getElementById("seedInput");
  const seedValLabel = document.getElementById("seedValLabel");
  if (seedInput && seedValLabel) {
    seedInput.addEventListener("input", () => {
      const val = seedInput.value.trim();
      STATE.gaParams.seed = val === "" ? null : parseInt(val, 10);
      seedValLabel.innerText = val === "" ? "Random" : val;
    });
  }

  // Dataset Subnav
  document.querySelectorAll(".subnav-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".subnav-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      renderDatasetTable(btn.dataset.sub);
    });
  });

  // Modal close
  document.getElementById("closeViolationsModal")?.addEventListener("click", () => {
    document.getElementById("violationsModal")?.classList.remove("active");
  });
  document.getElementById("viewViolationsBtn")?.addEventListener("click", openViolationsModal);
}

function bindSlider(inputId, valId, onChange) {
  const input = document.getElementById(inputId);
  const valSpan = document.getElementById(valId);
  if (input && valSpan) {
    input.addEventListener("input", (e) => {
      valSpan.innerText = e.target.value;
      onChange(e.target.value);
    });
  }
}

function toggleTuningDrawer() {
  document.getElementById("tuningDrawer")?.classList.toggle("active");
}

function showLoading(msg = "Computing timetable...") {
  const overlay = document.getElementById("loadingOverlay");
  const text = document.getElementById("loadingText");
  if (overlay && text) {
    text.innerText = msg;
    overlay.classList.add("active");
  }
}

function hideLoading() {
  document.getElementById("loadingOverlay")?.classList.remove("active");
}

function showAlertBanner(message) {
  const banner = document.getElementById("apiAlertBanner");
  const text = document.getElementById("apiAlertText");
  if (banner && text) {
    text.innerText = message;
    banner.classList.remove("hidden");
  }
}

function hideAlertBanner() {
  document.getElementById("apiAlertBanner")?.classList.add("hidden");
}

function setConnectionStatus(online) {
  const text = document.getElementById("connectionStatusText");
  const dot = document.getElementById("connectionStatusDot");
  if (text && dot) {
    text.innerText = online ? "Live API Active" : "Backend Offline";
    dot.style.backgroundColor = online ? "var(--accent-emerald)" : "var(--accent-rose)";
  }
}

// -------------------------------------------------------------
// API Calls
// -------------------------------------------------------------

async function fetchDataset() {
  showLoading("Loading university dataset...");
  try {
    const res = await fetch(`${API_BASE}/api/data`);
    if (!res.ok) throw new Error(`HTTP ${res.status}: Failed to load dataset`);
    const data = await res.json();
    applyLoadedDataset(data);
    setConnectionStatus(true);
    hideAlertBanner();

    // Generate initial baseline schedule from real backend
    await runGreedyBaseline();
  } catch (err) {
    console.error("API error:", err);
    setConnectionStatus(false);
    showAlertBanner("Could not reach FastAPI backend. Start uvicorn on 127.0.0.1:8000.");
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
      throw new Error(payload?.detail?.message || payload?.detail || "Failed to switch dataset");
    }
    applyLoadedDataset(payload);
    hideAlertBanner();
    await runGreedyBaseline();
  } catch (err) {
    console.error("Dataset switch error:", err);
    showAlertBanner(err.message);
  } finally {
    hideLoading();
  }
}

async function handleDatasetUpload(e) {
  e.preventDefault();
  const feedback = document.getElementById("uploadValidationFeedback");
  const formData = new FormData(e.target);

  showLoading("Validating and uploading CSV dataset...");
  try {
    const res = await fetch(`${API_BASE}/api/datasets/upload`, {
      method: "POST",
      body: formData
    });
    const payload = await res.json();
    if (!res.ok) {
      const errs = payload?.detail?.errors || [payload?.detail || "Validation failed"];
      if (feedback) {
        feedback.className = "upload-feedback is-error";
        feedback.innerHTML = `<strong>Validation Failed:</strong><br>${errs.join("<br>")}`;
      }
      return;
    }

    if (feedback) {
      feedback.className = "upload-feedback is-ok";
      feedback.innerText = `Dataset validated and loaded (${payload.courses_count} courses, ${payload.total_required_sessions} sessions).`;
    }

    const sel = document.getElementById("datasetSelect");
    if (sel) {
      if (![...sel.options].some(o => o.value === "custom")) {
        const opt = document.createElement("option");
        opt.value = "custom";
        opt.text = "Custom Uploaded Dataset";
        sel.add(opt);
      }
      sel.value = "custom";
    }

    applyLoadedDataset(payload);
    await runGreedyBaseline();
  } catch (err) {
    if (feedback) {
      feedback.className = "upload-feedback is-error";
      feedback.innerText = `Upload error: ${err.message}`;
    }
  } finally {
    hideLoading();
  }
}

function applyLoadedDataset(data) {
  STATE.dataset = data;
  STATE.activeDatasetName = data.dataset_name || "default";
  STATE.filters = { cohort: "ALL", room: "ALL", faculty: "ALL" };
  populateFilterSelects(data);
  updateProjectStats(data);
  updateDatasetCounts(data);
  renderDatasetTable("courses");
}

async function runGreedyBaseline() {
  showLoading("Generating Timetable (Greedy Baseline)...");
  try {
    const res = await fetch(`${API_BASE}/api/schedule/baseline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sort_strategy: "degree", dataset_name: STATE.activeDatasetName })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data?.detail?.message || "Baseline scheduling failed");
    hideAlertBanner();
    handleScheduleResult(data);
  } catch (err) {
    console.error("Error executing baseline:", err);
    showAlertBanner(err.message || "Error generating timetable.");
  } finally {
    hideLoading();
  }
}

async function runGeneticOptimizer() {
  showLoading("Optimizing Timetable using Multi-Objective GA...");
  try {
    const body = { ...STATE.gaParams, dataset_name: STATE.activeDatasetName };
    const res = await fetch(`${API_BASE}/api/schedule/genetic`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data?.detail?.message || "Genetic Algorithm optimization failed");
    hideAlertBanner();
    handleScheduleResult(data);
  } catch (err) {
    console.error("Error executing GA:", err);
    showAlertBanner(err.message || "Error running Genetic Algorithm.");
  } finally {
    hideLoading();
  }
}

async function runBenchmark() {
  showLoading("Benchmarking Greedy Baseline vs Multi-Objective GA...");
  try {
    const body = { ...STATE.gaParams, dataset_name: STATE.activeDatasetName };
    const res = await fetch(`${API_BASE}/api/schedule/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data?.detail?.message || "Comparison benchmark failed");
    STATE.comparisonData = data;
    hideAlertBanner();
    renderBenchmarkResults(data);
  } catch (err) {
    console.error("Benchmark error:", err);
    showAlertBanner(err.message || "Benchmark failed to run.");
  } finally {
    hideLoading();
  }
}

async function fetchExperiments() {
  const tbody = document.getElementById("experimentComparisonTbody");
  if (!tbody) return;
  try {
    const res = await fetch(`${API_BASE}/api/experiments`);
    if (!res.ok) return;
    const data = await res.json();
    if (!data.available || !data.comparison || data.comparison.length === 0) {
      tbody.innerHTML = `<tr><td colspan="10" style="text-align:center;color:var(--text-muted);">Experiment CSVs not generated yet.</td></tr>`;
      return;
    }

    tbody.innerHTML = data.comparison.map(r => `
      <tr>
        <td><strong>${r.dataset.toUpperCase()}</strong></td>
        <td>${r.method}</td>
        <td>${r.population_size}</td>
        <td>${r.generations}</td>
        <td>${r.mutation_rate}</td>
        <td>${r.crossover_rate}</td>
        <td><strong>${r.fitness_score}</strong></td>
        <td style="color:${Number(r.hard_violations) === 0 ? 'var(--accent-emerald)' : 'var(--accent-rose)'}">${r.hard_violations}</td>
        <td>${r.soft_violations} (${r.soft_penalties})</td>
        <td>${r.execution_time_ms}</td>
      </tr>
    `).join("");
  } catch (err) {
    console.warn("Experiments fetch skipped:", err);
  }
}

function exportScheduleCsv() {
  window.open(`${API_BASE}/api/export/csv`, "_blank");
}

// -------------------------------------------------------------
// View Renderers
// -------------------------------------------------------------

function updateProjectStats(data) {
  const labelMap = { default: "Default (Small)", small: "Small", medium: "Medium", large: "Large", custom: "Custom" };
  document.getElementById("statDatasetName").innerText = labelMap[data.dataset_name] || data.dataset_name;
  document.getElementById("statCourses").innerText = data.courses_count;
  document.getElementById("statSessions").innerText = data.total_required_sessions;
  document.getElementById("statCohorts").innerText = data.cohorts_count;
  document.getElementById("statFaculty").innerText = data.faculty_count;
  document.getElementById("statRooms").innerText = data.rooms_count;
  document.getElementById("statSlots").innerText = data.timeslots_count;
}

function handleScheduleResult(data) {
  STATE.activeSchedule = data.assignments;
  STATE.activeMetrics = data.metrics;
  STATE.activeViolations = data.violations || [];

  updateHeroMetrics(data.metrics);
  renderObjectiveBreakdown(data.metrics);
  renderInlineConflicts(data.metrics, STATE.activeViolations);
  renderActiveTimetableView();

  const label = document.getElementById("activeAlgoLabel");
  if (label) label.innerText = `${data.algorithm} (${data.metrics.execution_time_ms.toFixed(1)} ms)`;

  if (data.convergence_history && data.convergence_history.length > 0) {
    renderConvergenceChart(data.convergence_history);
  }
}

function updateHeroMetrics(m) {
  document.getElementById("heroFitnessVal").innerText = m.fitness_score;
  document.getElementById("heroHardVal").innerText = m.hard_violations_count;
  document.getElementById("heroSoftVal").innerText = m.soft_penalties_score;
  document.getElementById("heroSoftCountUnit").innerText = `pts (${m.soft_violations_count || 0} soft)`;
  document.getElementById("heroTimeVal").innerText = `${m.execution_time_ms.toFixed(1)} ms`;
  document.getElementById("heroUtilVal").innerText = `${m.room_utilization_pct}%`;

  const hardEl = document.getElementById("heroHardVal");
  const conflictSub = document.getElementById("heroConflictStatusText");
  const banner = document.getElementById("conflictStatusBanner");
  const bannerText = document.getElementById("conflictStatusBadgeText");
  const violBadge = document.getElementById("violationCountBadge");

  if (violBadge) violBadge.innerText = STATE.activeViolations.length;

  if (m.hard_violations_count === 0) {
    hardEl.style.color = "var(--accent-emerald)";
    if (conflictSub) conflictSub.innerText = "Conflict-free feasible schedule";
    if (banner && bannerText) {
      banner.className = "conflict-status-pill is-clean";
      bannerText.innerText = "✅ Conflict-Free Schedule";
    }
  } else {
    hardEl.style.color = "var(--accent-rose)";
    if (conflictSub) conflictSub.innerText = `Room: ${m.room_conflict_count} | Fac: ${m.faculty_conflict_count} | Cohort: ${m.cohort_conflict_count}`;
    if (banner && bannerText) {
      banner.className = "conflict-status-pill has-conflicts";
      bannerText.innerText = `⚠️ ${m.hard_violations_count} Hard Conflict(s)`;
    }
  }
}

function populateFilterSelects(data) {
  const cohortSel = document.getElementById("cohortFilter");
  const roomSel = document.getElementById("roomFilter");
  const facSel = document.getElementById("facultyFilter");

  if (cohortSel) {
    cohortSel.innerHTML = '<option value="ALL">All Cohorts</option>';
    data.cohorts.forEach(c => {
      cohortSel.innerHTML += `<option value="${c.cohort_id}">${c.cohort_name} (${c.cohort_id})</option>`;
    });
  }

  if (roomSel) {
    roomSel.innerHTML = '<option value="ALL">All Rooms</option>';
    data.rooms.forEach(r => {
      roomSel.innerHTML += `<option value="${r.room_id}">${r.room_name} [${r.is_lab ? 'Lab' : 'Lecture'}, cap ${r.capacity}]</option>`;
    });
  }

  if (facSel) {
    facSel.innerHTML = '<option value="ALL">All Faculty</option>';
    data.faculty.forEach(f => {
      facSel.innerHTML += `<option value="${f.faculty_id}">${f.name} (${f.faculty_id})</option>`;
    });
  }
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
  sorted.forEach(t => {
    const label = `${t.start_time} - ${t.end_time}`;
    if (!seen.has(label)) {
      seen.set(label, seen.size);
    }
  });
  return Array.from(seen.entries()).map(([label, index]) => ({ label, index }));
}

function renderActiveTimetableView() {
  const assignments = STATE.activeSchedule || [];
  const { cohort, room, faculty } = STATE.filters;

  const filtered = assignments.filter(a => {
    if (cohort !== "ALL" && a.cohort_id !== cohort) return false;
    if (room !== "ALL" && a.room_id !== room) return false;
    if (faculty !== "ALL" && a.faculty_id !== faculty) return false;
    return true;
  });

  const countChip = document.getElementById("filteredSessionsCount");
  if (countChip) countChip.innerText = `${filtered.length} session(s) displayed`;

  const matrixWrapper = document.getElementById("matrixGridWrapper");
  const groupedContainer = document.getElementById("groupedPerspectiveContainer");

  const mode = STATE.perspectiveMode;
  const shouldGroup =
    (mode === "faculty" && faculty === "ALL") ||
    (mode === "room" && room === "ALL") ||
    (mode === "cohort" && cohort === "ALL");

  if (shouldGroup) {
    matrixWrapper?.classList.add("hidden");
    groupedContainer?.classList.remove("hidden");
    renderGroupedPerspective(mode, filtered);
  } else {
    groupedContainer?.classList.add("hidden");
    matrixWrapper?.classList.remove("hidden");
    renderTimetableMatrix(filtered);
  }
}

function renderTimetableMatrix(filtered) {
  const tbody = document.getElementById("timetableBody");
  if (!tbody) return;

  const periods = getOrderedTimeslotPeriods();
  const periodMap = new Map(periods.map(p => [p.label, p.index]));
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri"];

  const gridMap = {};
  filtered.forEach(a => {
    const label = `${a.start_time} - ${a.end_time}`;
    const pIdx = periodMap.has(label) ? periodMap.get(label) : 0;
    const key = `${a.day}_${pIdx}`;
    if (!gridMap[key]) gridMap[key] = [];
    gridMap[key].push(a);
  });

  tbody.innerHTML = "";
  periods.forEach((slot, slotIdx) => {
    const tr = document.createElement("tr");

    const th = document.createElement("td");
    th.innerHTML = `
      <div class="time-slot-label">
        <span class="time-start-end">${slot.label}</span>
        <span class="time-slot-idx">Period ${slotIdx + 1}</span>
      </div>
    `;
    tr.appendChild(th);

    days.forEach(day => {
      const td = document.createElement("td");
      const sessions = gridMap[`${day}_${slotIdx}`] || [];

      if (sessions.length === 0) {
        td.innerHTML = `<div class="empty-cell">Free Slot</div>`;
      } else {
        const wrapper = document.createElement("div");
        wrapper.className = "session-cell-content";
        sessions.forEach(s => {
          const card = document.createElement("div");
          const isConflict = sessions.length > 1 && STATE.perspectiveMode !== "master";
          card.className = `session-card ${s.requires_lab ? 'is-lab' : ''} ${isConflict ? 'has-conflict' : ''}`;
          card.innerHTML = `
            <div class="session-header">
              <span class="course-code">${s.course_id}</span>
              <span class="tag-badge ${s.requires_lab ? 'lab-badge' : 'lecture-badge'}">
                ${s.requires_lab ? 'Lab' : 'Lecture'}
              </span>
            </div>
            <div class="course-title" title="${s.course_name}">${s.course_name}</div>
            <div class="session-meta">
              <span class="meta-chip">🏛️ ${s.room_id}</span>
              <span class="meta-chip">👥 ${s.cohort_id}</span>
              <span class="meta-chip">👤 ${s.faculty_id}</span>
            </div>
          `;
          wrapper.appendChild(card);
        });
        td.appendChild(wrapper);
      }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  });
}

function renderGroupedPerspective(mode, filtered) {
  const container = document.getElementById("groupedPerspectiveContainer");
  if (!container || !STATE.dataset) return;

  const dayOrder = { Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5 };
  const sortSessions = (list) => [...list].sort((a, b) => {
    const d = (dayOrder[a.day] || 9) - (dayOrder[b.day] || 9);
    return d !== 0 ? d : a.start_time.localeCompare(b.start_time);
  });

  let entities = [];
  if (mode === "faculty") {
    entities = STATE.dataset.faculty.map(f => ({
      id: f.faculty_id,
      title: f.name,
      sub: `${f.department} • Available: ${f.available_days.join(", ")}`,
      sessions: sortSessions(filtered.filter(a => a.faculty_id === f.faculty_id)),
      badgeFn: (s) => `${s.length} / ${f.max_hours_per_week} hrs`
    }));
  } else if (mode === "room") {
    entities = STATE.dataset.rooms.map(r => ({
      id: r.room_id,
      title: `${r.room_name} (${r.room_id})`,
      sub: `${r.building} • Capacity: ${r.capacity} • ${r.is_lab ? "Lab" : "Lecture Hall"}`,
      sessions: sortSessions(filtered.filter(a => a.room_id === r.room_id)),
      badgeFn: (s) => `${s.length} / ${STATE.dataset.timeslots_count} slots`
    }));
  } else {
    entities = STATE.dataset.cohorts.map(c => ({
      id: c.cohort_id,
      title: `${c.cohort_name} (${c.cohort_id})`,
      sub: `${c.department} • Size: ${c.size} students`,
      sessions: sortSessions(filtered.filter(a => a.cohort_id === c.cohort_id)),
      badgeFn: (s) => `${s.length} classes/wk`
    }));
  }

  container.innerHTML = entities.map(ent => {
    const rowsHtml = ent.sessions.length === 0
      ? `<tr><td colspan="4" style="color:var(--text-muted);text-align:center;">No classes assigned</td></tr>`
      : ent.sessions.map(s => `
        <tr>
          <td><strong>${s.day}</strong> ${s.start_time}</td>
          <td><strong>${s.course_id}</strong> ${s.course_name}</td>
          <td>${mode === "room" ? s.cohort_id : s.room_id}</td>
          <td>${mode === "faculty" ? s.cohort_id : s.faculty_id}</td>
        </tr>
      `).join("");

    const col3 = mode === "room" ? "Cohort" : "Room";
    const col4 = mode === "faculty" ? "Cohort" : "Faculty";

    return `
      <div class="entity-schedule-card">
        <div class="entity-card-header">
          <div>
            <h4>${ent.title}</h4>
            <div class="entity-card-sub">${ent.sub}</div>
          </div>
          <span class="entity-load-badge">${ent.badgeFn(ent.sessions)}</span>
        </div>
        <table class="entity-mini-table">
          <thead>
            <tr><th>Time</th><th>Course</th><th>${col3}</th><th>${col4}</th></tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    `;
  }).join("");
}

function renderObjectiveBreakdown(metrics) {
  const container = document.getElementById("objectiveBreakdownBars");
  if (!container) return;
  const bd = metrics.objective_breakdown || {};

  const items = [
    { label: "Cohort Idle Gaps", val: bd.cohort_gaps ?? 0 },
    { label: "Faculty Idle Gaps", val: bd.faculty_gaps ?? 0 },
    { label: "Faculty Workload Balance", val: bd.faculty_workload_balance ?? 0 },
    { label: "Room Capacity Allocation", val: bd.room_capacity_allocation ?? 0 },
    { label: "Timeslot Utilization", val: bd.timeslot_utilization ?? 0 },
    { label: "Course Weekly Spread", val: bd.course_distribution ?? 0 }
  ];

  const maxVal = Math.max(...items.map(i => i.val), 20);
  container.innerHTML = items.map(item => {
    const pct = Math.min(100, Math.round((item.val / maxVal) * 100));
    return `
      <div class="obj-row">
        <div class="obj-label-row">
          <span>${item.label}</span>
          <strong>${item.val} pts</strong>
        </div>
        <div class="obj-track">
          <div class="obj-fill" style="width:${pct}%"></div>
        </div>
      </div>
    `;
  }).join("");
}

function renderInlineConflicts(metrics, violations) {
  const pill = document.getElementById("conflictSummaryPill");
  const list = document.getElementById("inlineConflictList");
  if (!pill || !list) return;

  if (metrics.hard_violations_count === 0) {
    pill.innerText = "0 Hard Conflicts";
    pill.style.background = "hsla(158, 64%, 52%, 0.16)";
    pill.style.color = "var(--accent-emerald)";
  } else {
    pill.innerText = `${metrics.hard_violations_count} Hard Conflicts`;
    pill.style.background = "hsla(350, 89%, 60%, 0.16)";
    pill.style.color = "var(--accent-rose)";
  }

  if (violations.length === 0) {
    list.innerHTML = `<div style="color:var(--accent-emerald);padding:1rem;text-align:center;">🎉 Conflict-free and zero soft penalties!</div>`;
    return;
  }

  const preview = violations.slice(0, 8);
  list.innerHTML = preview.map(v => `
    <div class="violation-card ${v.violation_type === 'SOFT' ? 'soft-viol' : ''}">
      <div class="violation-badge">[${v.violation_type}] ${v.code} (Penalty: ${v.severity})</div>
      <div style="font-size:0.82rem;">${v.description}</div>
    </div>
  `).join("") + (violations.length > 8 ? `<div style="font-size:0.78rem;color:var(--text-muted);text-align:center;">+ ${violations.length - 8} more (click Conflict Report to inspect all)</div>` : "");
}

function renderBenchmarkResults(data) {
  const b = data.baseline.metrics;
  const g = data.genetic.metrics;

  document.getElementById("baseFitVal").innerText = b.fitness_score;
  document.getElementById("baseHardVal").innerText = b.hard_violations_count;
  document.getElementById("baseSoftVal").innerText = `${b.soft_penalties_score} (${b.soft_violations_count || 0})`;
  document.getElementById("baseTimeVal").innerText = `${b.execution_time_ms.toFixed(1)} ms`;
  document.getElementById("baseUtilVal").innerText = `${b.room_utilization_pct}%`;

  document.getElementById("gaFitVal").innerText = g.fitness_score;
  document.getElementById("gaHardVal").innerText = g.hard_violations_count;
  document.getElementById("gaSoftVal").innerText = `${g.soft_penalties_score} (${g.soft_violations_count || 0})`;
  document.getElementById("gaTimeVal").innerText = `${g.execution_time_ms.toFixed(1)} ms`;
  document.getElementById("gaUtilVal").innerText = `${g.room_utilization_pct}%`;

  if (data.genetic.convergence_history) {
    renderConvergenceChart(data.genetic.convergence_history);
  }
}

function renderConvergenceChart(history) {
  const canvas = document.getElementById("convergenceCanvas");
  if (!canvas || !history || history.length === 0) return;

  const ctx = canvas.getContext("2d");
  const width = canvas.width;
  const height = canvas.height;
  ctx.clearRect(0, 0, width, height);

  const padding = 42;
  const chartW = width - padding * 2;
  const chartH = height - padding * 2;

  const maxFit = Math.max(...history.map(h => h.best_fitness), 1000);
  const minFit = Math.min(...history.map(h => h.avg_fitness || h.best_fitness), 0);

  ctx.strokeStyle = "rgba(255, 255, 255, 0.07)";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = padding + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(padding, y);
    ctx.lineTo(width - padding, y);
    ctx.stroke();

    const val = Math.round(maxFit - ((maxFit - minFit) / 4) * i);
    ctx.fillStyle = "rgba(255, 255, 255, 0.45)";
    ctx.font = "11px sans-serif";
    ctx.fillText(`${val}`, 6, y + 4);
  }

  drawLine(history.map((h, i) => ({
    x: padding + (chartW / (history.length - 1 || 1)) * i,
    y: padding + chartH - ((h.best_fitness - minFit) / (maxFit - minFit || 1)) * chartH
  })), "#10B981", 3);

  if (history[0].avg_fitness !== undefined) {
    drawLine(history.map((h, i) => ({
      x: padding + (chartW / (history.length - 1 || 1)) * i,
      y: padding + chartH - ((h.avg_fitness - minFit) / (maxFit - minFit || 1)) * chartH
    })), "#6366F1", 2, true);
  }

  function drawLine(points, color, strokeWidth = 2, dashed = false) {
    if (points.length === 0) return;
    ctx.strokeStyle = color;
    ctx.lineWidth = strokeWidth;
    ctx.beginPath();
    ctx.setLineDash(dashed ? [4, 4] : []);
    ctx.moveTo(points[0].x, points[0].y);
    for (let i = 1; i < points.length; i++) {
      ctx.lineTo(points[i].x, points[i].y);
    }
    ctx.stroke();
    ctx.setLineDash([]);
  }
}

function updateDatasetCounts(data) {
  document.getElementById("dsCoursesCount").innerText = data.courses_count;
  document.getElementById("dsRoomsCount").innerText = data.rooms_count;
  document.getElementById("dsFacultyCount").innerText = data.faculty_count;
  document.getElementById("dsCohortsCount").innerText = data.cohorts_count;
  document.getElementById("dsSlotsCount").innerText = data.timeslots_count;
}

function renderDatasetTable(category) {
  const thead = document.getElementById("datasetThead");
  const tbody = document.getElementById("datasetTbody");
  if (!thead || !tbody || !STATE.dataset) return;

  thead.innerHTML = "";
  tbody.innerHTML = "";

  if (category === "courses") {
    thead.innerHTML = `<tr><th>Course ID</th><th>Course Name</th><th>Cohort</th><th>Faculty ID</th><th>Credits</th><th>Lab Req</th></tr>`;
    STATE.dataset.courses.forEach(c => {
      tbody.innerHTML += `<tr><td><strong>${c.course_id}</strong></td><td>${c.course_name}</td><td>${c.cohort_id}</td><td>${c.faculty_id}</td><td>${c.credits}</td><td>${c.requires_lab ? '✅ Yes' : 'No'}</td></tr>`;
    });
  } else if (category === "rooms") {
    thead.innerHTML = `<tr><th>Room ID</th><th>Room Name</th><th>Capacity</th><th>Type</th><th>Building</th></tr>`;
    STATE.dataset.rooms.forEach(r => {
      tbody.innerHTML += `<tr><td><strong>${r.room_id}</strong></td><td>${r.room_name}</td><td>${r.capacity} seats</td><td>${r.is_lab ? '🔬 Lab' : 'Lecture'}</td><td>${r.building}</td></tr>`;
    });
  } else if (category === "faculty") {
    thead.innerHTML = `<tr><th>Faculty ID</th><th>Name</th><th>Department</th><th>Max Hrs/Wk</th><th>Available Days</th></tr>`;
    STATE.dataset.faculty.forEach(f => {
      tbody.innerHTML += `<tr><td><strong>${f.faculty_id}</strong></td><td>${f.name}</td><td>${f.department}</td><td>${f.max_hours_per_week} hrs</td><td>${f.available_days.join(", ")}</td></tr>`;
    });
  } else if (category === "cohorts") {
    thead.innerHTML = `<tr><th>Cohort ID</th><th>Cohort Name</th><th>Size</th><th>Department</th></tr>`;
    STATE.dataset.cohorts.forEach(c => {
      tbody.innerHTML += `<tr><td><strong>${c.cohort_id}</strong></td><td>${c.cohort_name}</td><td>${c.size} students</td><td>${c.department}</td></tr>`;
    });
  } else if (category === "timeslots") {
    thead.innerHTML = `<tr><th>Timeslot ID</th><th>Day</th><th>Start Time</th><th>End Time</th><th>Slot Index</th></tr>`;
    STATE.dataset.timeslots.forEach(t => {
      tbody.innerHTML += `<tr><td><strong>${t.timeslot_id}</strong></td><td>${t.day}</td><td>${t.start_time}</td><td>${t.end_time}</td><td>${t.slot_index}</td></tr>`;
    });
  }
}

function openViolationsModal() {
  const modal = document.getElementById("violationsModal");
  const list = document.getElementById("violationsList");
  if (!modal || !list) return;

  list.innerHTML = "";
  if (STATE.activeViolations.length === 0) {
    list.innerHTML = `<div style="text-align: center; color: var(--accent-emerald); padding: 2rem;">🎉 Conflict-free schedule! Zero constraint violations detected.</div>`;
  } else {
    STATE.activeViolations.forEach(v => {
      list.innerHTML += `
        <div class="violation-card ${v.violation_type === 'SOFT' ? 'soft-viol' : ''}">
          <div class="violation-badge">[${v.violation_type}] ${v.code} (Penalty: ${v.severity})</div>
          <div>${v.description}</div>
        </div>
      `;
    });
  }

  modal.classList.add("active");
}
