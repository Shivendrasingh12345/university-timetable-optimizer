/**
 * UniOptima Frontend Controller (Vanilla JavaScript)
 * SC05 M1 Capstone: University Timetable Optimizer
 */

// Determine API Base URL (supports both standalone browser & FastAPI static server)
const API_BASE = window.location.port === "8000" || window.location.pathname.startsWith("/static")
  ? window.location.origin
  : "http://127.0.0.1:8000";

const STATE = {
  activeTab: "timetable",
  dataset: null,
  activeSchedule: null,
  activeViolations: [],
  comparisonData: null,
  filters: {
    cohort: "ALL",
    room: "ALL",
    faculty: "ALL"
  },
  gaParams: {
    population_size: 40,
    generations: 80,
    mutation_rate: 0.15,
    crossover_rate: 0.85
  }
};

// Standard Day & Timeslot definitions
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"];
const TIMESLOTS = [
  { id: "SLOT_1", label: "09:00 - 10:00", index: 0 },
  { id: "SLOT_2", label: "10:00 - 11:00", index: 1 },
  { id: "SLOT_3", label: "11:15 - 12:15", index: 2 },
  { id: "SLOT_4", label: "13:30 - 14:30", index: 3 },
  { id: "SLOT_5", label: "14:30 - 15:30", index: 4 }
];

document.addEventListener("DOMContentLoaded", () => {
  initUI();
  fetchDataset();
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

      if (target === "comparison" && STATE.comparisonData) {
        renderConvergenceChart(STATE.comparisonData.genetic.convergence_history);
      }
    });
  });

  // Action Buttons
  document.getElementById("runBaselineBtn").addEventListener("click", runGreedyBaseline);
  document.getElementById("runGeneticBtn").addEventListener("click", runGeneticOptimizer);
  document.getElementById("runBenchmarkBtn")?.addEventListener("click", runBenchmark);
  document.getElementById("exportCsvBtn")?.addEventListener("click", exportScheduleCsv);
  document.getElementById("toggleTuneBtn")?.addEventListener("click", toggleTuningDrawer);

  // Filters
  document.getElementById("cohortFilter")?.addEventListener("change", (e) => {
    STATE.filters.cohort = e.target.value;
    renderTimetableGrid();
  });
  document.getElementById("roomFilter")?.addEventListener("change", (e) => {
    STATE.filters.room = e.target.value;
    renderTimetableGrid();
  });
  document.getElementById("facultyFilter")?.addEventListener("change", (e) => {
    STATE.filters.faculty = e.target.value;
    renderTimetableGrid();
  });

  // GA Tuning inputs
  bindSlider("popSizeInput", "popSizeVal", (v) => STATE.gaParams.population_size = parseInt(v));
  bindSlider("gensInput", "gensVal", (v) => STATE.gaParams.generations = parseInt(v));
  bindSlider("mutRateInput", "mutRateVal", (v) => STATE.gaParams.mutation_rate = parseFloat(v));
  bindSlider("crossRateInput", "crossRateVal", (v) => STATE.gaParams.crossover_rate = parseFloat(v));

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
    document.getElementById("violationsModal").classList.remove("active");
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
  const box = document.getElementById("tuningDrawer");
  if (box) box.classList.toggle("active");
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
  const overlay = document.getElementById("loadingOverlay");
  if (overlay) overlay.classList.remove("active");
}

// -------------------------------------------------------------
// API Calls
// -------------------------------------------------------------

async function fetchDataset() {
  showLoading("Loading university dataset...");
  try {
    const res = await fetch(`${API_BASE}/api/data`);
    if (!res.ok) throw new Error("Failed to load dataset");
    const data = await res.json();
    STATE.dataset = data;
    populateFilterSelects(data);
    updateDatasetCounts(data);
    renderDatasetTable("courses");

    // Automatically run baseline on first load
    await runGreedyBaseline();
  } catch (err) {
    console.error("API error:", err);
    document.getElementById("connectionStatusText").innerText = "Backend Offline";
    document.getElementById("connectionStatusDot").style.backgroundColor = "#EF4444";
  } finally {
    hideLoading();
  }
}

async function runGreedyBaseline() {
  showLoading("Executing Greedy Baseline Heuristic...");
  try {
    const res = await fetch(`${API_BASE}/api/schedule/baseline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sort_strategy: "degree" })
    });
    if (!res.ok) throw new Error("Baseline scheduling failed");
    const data = await res.json();
    handleScheduleResult(data);
  } catch (err) {
    console.error("Error executing baseline:", err);
    alert("Error executing baseline. Ensure FastAPI backend is running.");
  } finally {
    hideLoading();
  }
}

async function runGeneticOptimizer() {
  showLoading("Executing Genetic Algorithm Evolution...");
  try {
    const res = await fetch(`${API_BASE}/api/schedule/genetic`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(STATE.gaParams)
    });
    if (!res.ok) throw new Error("Genetic Algorithm failed");
    const data = await res.json();
    handleScheduleResult(data);
  } catch (err) {
    console.error("Error executing GA:", err);
    alert("Error executing Genetic Algorithm. Check backend server.");
  } finally {
    hideLoading();
  }
}

async function runBenchmark() {
  showLoading("Benchmarking Greedy Baseline vs Genetic Algorithm...");
  try {
    const res = await fetch(`${API_BASE}/api/schedule/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(STATE.gaParams)
    });
    if (!res.ok) throw new Error("Comparison benchmark failed");
    const data = await res.json();
    STATE.comparisonData = data;
    renderBenchmarkResults(data);
  } catch (err) {
    console.error("Benchmark error:", err);
    alert("Benchmark failed to run. Check backend logs.");
  } finally {
    hideLoading();
  }
}

function exportScheduleCsv() {
  window.open(`${API_BASE}/api/export/csv`, "_blank");
}

// -------------------------------------------------------------
// View Renderers
// -------------------------------------------------------------

function handleScheduleResult(data) {
  STATE.activeSchedule = data.assignments;
  STATE.activeViolations = data.violations || [];
  updateHeroMetrics(data.metrics, data.algorithm);
  renderTimetableGrid();

  const label = document.getElementById("activeAlgoLabel");
  if (label) label.innerText = `${data.algorithm} (${data.metrics.execution_time_ms.toFixed(1)} ms)`;

  if (data.convergence_history && data.convergence_history.length > 0) {
    renderConvergenceChart(data.convergence_history);
  }
}

function updateHeroMetrics(m, algoName) {
  document.getElementById("heroFitnessVal").innerText = m.fitness_score;
  document.getElementById("heroHardVal").innerText = m.hard_violations_count;
  document.getElementById("heroSoftVal").innerText = m.soft_penalties_score;
  document.getElementById("heroTimeVal").innerText = `${m.execution_time_ms.toFixed(1)} ms`;
  document.getElementById("heroUtilVal").innerText = `${m.room_utilization_pct}%`;

  // Color indicators
  const hardEl = document.getElementById("heroHardVal");
  if (m.hard_violations_count === 0) {
    hardEl.style.color = "var(--accent-emerald)";
  } else {
    hardEl.style.color = "var(--accent-rose)";
  }
}

function populateFilterSelects(data) {
  const cohortSel = document.getElementById("cohortFilter");
  const roomSel = document.getElementById("roomFilter");
  const facSel = document.getElementById("facultyFilter");

  if (cohortSel) {
    cohortSel.innerHTML = '<option value="ALL">All Cohorts (Master Timetable)</option>';
    data.cohorts.forEach(c => {
      cohortSel.innerHTML += `<option value="${c.cohort_id}">${c.cohort_name} (${c.cohort_id})</option>`;
    });
  }

  if (roomSel) {
    roomSel.innerHTML = '<option value="ALL">All Rooms</option>';
    data.rooms.forEach(r => {
      roomSel.innerHTML += `<option value="${r.room_id}">${r.room_name} [${r.is_lab ? 'Lab' : 'Lecture'}]</option>`;
    });
  }

  if (facSel) {
    facSel.innerHTML = '<option value="ALL">All Faculty</option>';
    data.faculty.forEach(f => {
      facSel.innerHTML += `<option value="${f.faculty_id}">${f.name}</option>`;
    });
  }
}

function renderTimetableGrid() {
  const tbody = document.getElementById("timetableBody");
  if (!tbody) return;

  const assignments = STATE.activeSchedule || [];
  const { cohort, room, faculty } = STATE.filters;

  // Filter assignments
  const filtered = assignments.filter(a => {
    if (cohort !== "ALL" && a.cohort_id !== cohort) return false;
    if (room !== "ALL" && a.room_id !== room) return false;
    if (faculty !== "ALL" && a.faculty_id !== faculty) return false;
    return true;
  });

  // Group by (Day, SlotIndex)
  const gridMap = {};
  filtered.forEach(a => {
    const ts = STATE.dataset?.timeslots?.find(t => t.timeslot_id === a.timeslot_id);
    const day = a.day || (ts ? ts.day : "Mon");
    const slotIdx = ts ? (ts.slot_index % 5) : 0;
    const key = `${day}_${slotIdx}`;
    if (!gridMap[key]) gridMap[key] = [];
    gridMap[key].push(a);
  });

  tbody.innerHTML = "";

  TIMESLOTS.forEach((slot, slotIdx) => {
    const tr = document.createElement("tr");

    // Timeslot label cell
    const th = document.createElement("td");
    th.innerHTML = `
      <div class="time-slot-label">
        <span class="time-start-end">${slot.label}</span>
        <span class="time-slot-idx">Period ${slotIdx + 1}</span>
      </div>
    `;
    tr.appendChild(th);

    // Day columns
    DAYS.forEach(day => {
      const td = document.createElement("td");
      const key = `${day}_${slotIdx}`;
      const sessions = gridMap[key] || [];

      if (sessions.length === 0) {
        td.innerHTML = `<div class="empty-cell">Free Slot</div>`;
      } else {
        const wrapper = document.createElement("div");
        wrapper.className = "session-cell-content";

        sessions.forEach(s => {
          const card = document.createElement("div");
          const isConflict = sessions.length > 1;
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

function renderBenchmarkResults(data) {
  const b = data.baseline.metrics;
  const g = data.genetic.metrics;

  document.getElementById("baseFitVal").innerText = b.fitness_score;
  document.getElementById("baseHardVal").innerText = b.hard_violations_count;
  document.getElementById("baseSoftVal").innerText = b.soft_penalties_score;
  document.getElementById("baseTimeVal").innerText = `${b.execution_time_ms.toFixed(1)} ms`;
  document.getElementById("baseUtilVal").innerText = `${b.room_utilization_pct}%`;

  document.getElementById("gaFitVal").innerText = g.fitness_score;
  document.getElementById("gaHardVal").innerText = g.hard_violations_count;
  document.getElementById("gaSoftVal").innerText = g.soft_penalties_score;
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

  const padding = 40;
  const chartW = width - padding * 2;
  const chartH = height - padding * 2;

  // Find min & max fitness
  const maxFit = Math.max(...history.map(h => h.best_fitness), 1000);
  const minFit = Math.min(...history.map(h => h.avg_fitness || h.best_fitness), 0);

  // Background Grid Lines
  ctx.strokeStyle = "rgba(255, 255, 255, 0.07)";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = padding + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(padding, y);
    ctx.lineTo(width - padding, y);
    ctx.stroke();

    const val = Math.round(maxFit - ((maxFit - minFit) / 4) * i);
    ctx.fillStyle = "rgba(255, 255, 255, 0.4)";
    ctx.font = "10px sans-serif";
    ctx.fillText(`${val}`, 8, y + 4);
  }

  // Draw Best Fitness Line (Emerald)
  drawLine(history.map((h, i) => ({
    x: padding + (chartW / (history.length - 1 || 1)) * i,
    y: padding + chartH - ((h.best_fitness - minFit) / (maxFit - minFit || 1)) * chartH
  })), "#10B981", 3);

  // Draw Avg Fitness Line (Indigo)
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
    if (dashed) ctx.setLineDash([4, 4]);
    else ctx.setLineDash([]);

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
    list.innerHTML = `<div style="text-align: center; color: var(--accent-emerald); padding: 2rem;">🎉 Perfect schedule! Zero constraint violations detected.</div>`;
  } else {
    STATE.activeViolations.forEach(v => {
      list.innerHTML += `
        <div class="violation-card ${v.violation_type === 'SOFT' ? 'soft-viol' : ''}">
          <div class="violation-badge">[${v.violation_type}] ${v.code} (Severity: ${v.severity})</div>
          <div>${v.description}</div>
        </div>
      `;
    });
  }

  modal.classList.add("active");
}
