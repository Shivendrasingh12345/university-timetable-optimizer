# Advanced Optimization Engine Documentation

This document describes the architecture, mathematical formulation, genetic operators, constraint repair engine, and measured experimental results of the upgraded **University Timetable Optimizer** engine (`backend/app/services/`).

---

## 1. Chromosome Representation

Each candidate timetable (`Individual`) is encoded as a fixed-length ordered list of atomic `Gene` objects, where the length equals the total required weekly sessions $\sum_{c \in C} \text{credits}(c)$:

```text
Gene = (course, room_id, timeslot_id, faculty_id)
```

- Every gene decodes directly into an `Assignment` containing Course ID, Faculty ID, Classroom ID, Cohort ID, Day, Start Time, and End Time.
- Because all chromosomes share the same indexed session template, required course session counts are preserved structurally across crossover and mutation.
- `Individual.signature()` produces a hashable tuple of `(course_id, room_id, timeslot_id, faculty_id)` to detect and prevent duplicate chromosomes during initialization and elitism.

---

## 2. Initial Population Strategy

`_initialize_population()` builds a diverse, constraint-aware initial population controlled by a deterministic `random.Random(seed)` generator:

- **70% Constraint-Aware Guided Individuals:** Sessions are visited in a randomized order and placed using `_guided_gene()`, which evaluates candidate `(room, timeslot)` pairs against live occupancy sets (room, faculty, cohort) and room capacity fit.
- **30% Exploratory Random Individuals:** Drawn from precomputed compatible rooms (lab/non-lab and capacity-compliant) and faculty-available timeslots to maintain global diversity.
- **Duplicate Avoidance:** Candidate signatures are checked against `seen_signatures` (with up to 4 retries) to prevent identical initial chromosomes.

---

## 3. Selection Methods

Two configurable selection strategies are supported via `selection_strategy`:

1. **Tournament Selection (`"tournament"`, default):** Randomly samples $k = \text{tournament\_size}$ (default 4) individuals and selects the highest-fitness winner. Maintains steady selection pressure without premature takeover.
2. **Roulette Wheel Selection (`"roulette"`):** Fitness-proportionate selection with safe positive shifting ($w_i = \max(0.01, f_i + \text{shift})$) so zero or near-zero fitness values never cause division-by-zero errors.

Empirical 3–5 seed testing confirmed Tournament Selection achieves significantly higher mean fitness (`904.30` vs `798.27`) under identical settings, justifying it as the default.

---

## 4. Crossover Method

`_crossover(parent1, parent2)` performs **timetable-aware uniform crossover** controlled by `crossover_rate`:

- For each aligned session index $i$, child genes are inherited from `parent1` or `parent2` with probability $0.5$.
- Because both parents follow the exact required session index template, crossover **never drops, duplicates, or corrupts required course sessions**.

---

## 5. Mutation Method

`_mutate(ind)` combines conflict-targeted repair bias with **multi-operator timetable-aware mutation** controlled by `mutation_rate`:

1. **Conflict-Guided Move:** Samples low-conflict `(room, timeslot)` pairs for conflicting genes.
2. **Timeslot Shift:** Changes only the timeslot while preserving the assigned classroom.
3. **Classroom Change:** Changes only the classroom while preserving the timeslot.
4. **Day Shift:** Moves a session to a different available day for the assigned faculty.
5. **Compatible Swap:** Swaps timeslots between two sessions when both faculty day-availability constraints remain satisfied.
6. **Optional Faculty Reassignment (`allow_faculty_mutation=False` by default):** Reassigns faculty only when explicitly permitted and another same-department instructor exists.

---

## 6. Elitism

`_select_elites(population)` preserves up to `elitism_count` (default 2) **distinct** top-performing chromosomes each generation (deduplicated by `signature()`). This guarantees:
- Best fitness is monotonically non-decreasing across generations.
- Duplicate clones do not crowd out population diversity.

---

## 7. Constraint Repair Mechanism (`constraint_repair.py`)

`ConstraintRepairer` resolves hard violations after crossover/mutation and on the final best schedule:

- **Handled Hard Constraints:** Room double-booking, faculty double-booking, cohort double-booking, room capacity deficits, lab mismatches, faculty day unavailability, invalid room/timeslot IDs, and missing required course sessions.
- **Strict Improvement Rule:** A candidate `(room, timeslot)` move is applied **only when it strictly lowers the conflict score**.
- **Session Preservation:** Restores any missing sessions up to `course.credits`.
- **Honest Validation & Reporting:** Runs `ConstraintValidator` at the end of repair and returns `RepairStats` (`attempts`, `repairs_applied`, `missing_sessions_restored`, `initial_hard_violations`, `final_hard_violations`, `fully_repaired`, `remaining_violation_codes`). Infeasible timetables are never silently marked valid.

---

## 8. Two-Tier Feasibility-First Fitness Function (`fitness.py`)

Hard and soft constraints are evaluated separately using configurable `FitnessWeights`:

### Hard Constraints (Must Not Be Violated)
- Room double-booking (`250.0` / conflict)
- Faculty double-booking (`250.0` / conflict)
- Cohort double-booking (`250.0` / conflict)
- Lab room mismatch (`200.0`)
- Room capacity deficit (`200.0`)
- Faculty day unavailability (`200.0`)
- Faculty weekly hour overload (`200.0` / excess hr)
- Invalid room, timeslot, or faculty reference (`250.0`)
- Missing required course session (`300.0` / missing session, when completeness checking is enabled)

### Soft Constraints (Quality Optimization)
- Student cohort idle gaps (`12.0` / hr)
- Faculty idle gaps (`8.0` / hr)
- Faculty daily overload > 3 hrs (`12.0`) and weekday spread imbalance (`8.0`)
- Room capacity waste beyond buffer (`0.4` / excess seat)
- Course daily cramming (`10.0`)
- Weekday timeslot distribution imbalance (`4.0`)
- Non-preferred late timeslots (`3.0`)

### Mathematical Formula

Let $H$ be the hard violation count, $P_{\text{hard}}$ the hard penalty, $P_{\text{soft}}$ the soft penalty, and $S = 250.0$ the scale parameter:

$$\text{Fitness} = \begin{cases} 500 + \dfrac{500}{1 + P_{\text{soft}} / S}, & \text{if } H = 0 \quad \text{(range: }(500, 1000]\text{)} \\[10pt] \dfrac{500}{1 + (P_{\text{hard}} + 0.1 \cdot P_{\text{soft}}) / S}, & \text{if } H > 0 \quad \text{(range: }(0, 500)\text{)} \end{cases}$$

**Key Property:** Every feasible schedule ($> 500$) strictly dominates every infeasible schedule ($< 500$), while maintaining smooth selection pressure inside both regimes.

---

## 9. Algorithm Comparison Methodology & Measured Results

Both algorithms are benchmarked in `backend/app/services/benchmark.py` on identical datasets using `time.perf_counter()` and fixed random seeds.

### Measured Results (`small` dataset — 16 courses, 45 required sessions)

Configuration: `population_size=40`, `generations=80`, `mutation_rate=0.05`, `crossover_rate=0.80`, `elitism_count=2`, `enable_repair=True`.

| Metric | Greedy Baseline | GA — Tournament (5 runs, seeds 42–46) | GA — Roulette (3 runs, seeds 42–44) |
|---|---|---|---|
| **Fitness Score** | `644.68` | **Mean `904.30`** (Best `949.64`, Worst `856.13`, Std `34.29`) | Mean `798.27` (Best `808.64`, Worst `792.74`, Std `8.99`) |
| **Hard Violations** | `0` | **`0.0`** | `0.0` |
| **Feasibility Rate** | `100.0%` | **`100.0%`** | `100.0%` |
| **Soft Penalties** | `614.0` | **`61.0`** (-90.1% vs Greedy) | `169.33` |
| **Execution Time (ms)** | `3.94 ms` | `2059.91 ms` | `2291.77 ms` |
| **Scheduled / Unscheduled** | `45 / 0` | `45 / 0` | `45 / 0` |

### Saved Artifacts
- Benchmark Report: `results/reports/advanced_benchmark_report.json`
- Best Timetable CSV: `results/timetables/advanced_best_ga_timetable.csv`
- Charts:
  - `results/charts/advanced_greedy_vs_ga_comparison.png`
  - `results/charts/advanced_ga_convergence.png`
  - `results/charts/advanced_repeated_runs.png`

---

## 10. Known Limitations

- **Runtime Trade-off:** The Genetic Algorithm takes ~2 seconds on the small dataset (vs ~4 ms for Greedy) in exchange for a ~90% reduction in soft penalties.
- **Over-Constrained Datasets:** When required sessions exceed available conflict-free room/faculty slots, neither Greedy nor GA can eliminate physical impossibility; both honestly report remaining hard violations and score below `500.0`.
- **In-Memory Latest Result:** FastAPI's `/api/schedule/results` and `/api/schedule/violations` endpoints reflect the active process's latest run and reset on server restart.
