# GA Experiment Report — University Timetable Optimizer (M2)

## Executive Summary

This report documents the M2 hyperparameter experiment results for the multi-objective Genetic Algorithm (GA) applied to the University Timetable Optimization problem. A total of **243 GA runs** (81 configurations × 3 datasets) were executed with a fixed random seed (`42`) for reproducibility.

---

## Experiment Setup

### Parameter Grid

| Parameter | Values Tested |
|---|---|
| Population Size | 20, 50, 100 |
| Generations | 50, 100, 200 |
| Mutation Rate | 0.01, 0.05, 0.10 |
| Crossover Rate | 0.70, 0.80, 0.90 |

**Total combinations:** 3 × 3 × 3 × 3 = **81 configurations per dataset** (243 total runs).

### Dataset Specifications

| Dataset | Courses | Sessions | Cohorts | Rooms | Faculty | Timeslots | Feasibility |
|---|---|---|---|---|---|---|---|
| Small | 16 | 45 | 4 | 6 | 6 | 25 | 100.0% feasible configs |
| Medium | 32 | 88 | 8 | 10 | 12 | 30 | 100.0% feasible configs |
| Large | 60 | 165 | 15 | 18 | 22 | 35 | 93.8% feasible configs |

### Evaluation Metrics

1. **Final Fitness Score** (0–1000, higher = better)
2. **Hard Violations** (0 = feasible, > 0 = infeasible)
3. **Soft Violations** (quality improvements)
4. **Soft Penalty Score** (lower = better quality)
5. **Execution Time (ms)**
6. **Room Utilization %**
7. **Initial Best Fitness** (generation 0)
8. **Fitness Gain** (final − initial)
9. **95% Convergence Generation** (generation reaching 95% of final gain)

---

## Results Summary (Observed from `experiments/ga_comparison.csv`)

### Small Dataset

| Method | Config | Fitness | Hard Violations | Soft Violations | Soft Penalties | Exec Time (ms) | Room Util % |
|---|---|---|---|---|---|---|---|
| Greedy Baseline | MCVF (degree) | 297.62 | 0 | 34 | 590.0 | 7.38 | 97.77% |
| GA Mean (81 Configs) | 81-run mean | 732.41 | 0.0 | 7.32 | 103.68 | 1932.92 | 90.16% |
| **Best GA Config** | `pop=50, gen=200, mut=0.01, cross=0.70` | **961.54** | **0** | **0** | **10.0** | **2487.04** | **93.24%** |

### Medium Dataset

| Method | Config | Fitness | Hard Violations | Soft Violations | Soft Penalties | Exec Time (ms) | Room Util % |
|---|---|---|---|---|---|---|---|
| Greedy Baseline | MCVF (degree) | 161.46 | 0 | 68 | 1298.4 | 9.42 | 96.86% |
| GA Mean (81 Configs) | 81-run mean | 397.01 | 0.0 | 33.56 | 469.49 | 3319.01 | 89.98% |
| **Best GA Config** | `pop=100, gen=200, mut=0.01, cross=0.70` | **854.99** | **0** | **1** | **42.4** | **9965.38** | **92.96%** |

### Large Dataset

| Method | Config | Fitness | Hard Violations | Soft Violations | Soft Penalties | Exec Time (ms) | Room Util % |
|---|---|---|---|---|---|---|---|
| Greedy Baseline | MCVF (degree) | 84.80 | 0 | 118 | 2698.0 | 30.77 | 97.40% |
| GA Mean (81 Configs) | 81-run mean | 154.47 | 0.07 | 103.78 | 1641.7 | 5982.64 | 88.26% |
| **Best GA Config** | `pop=100, gen=200, mut=0.01, cross=0.80` | **412.54** | **0** | **31** | **356.0** | **17058.36** | **89.61%** |

---

## Parameter Sensitivity Analysis

1. **Mutation Rate (`0.01` vs `0.05` vs `0.10`):**
   - `0.01` consistently achieved the highest fitness across all three datasets. Because the M2 GA uses conflict-guided repair mutation (`_guided_gene()`), a low random mutation rate preserves high-quality building blocks while still repairing remaining conflicts.
   - `0.10` disrupted good partial schedules and yielded the lowest mean fitness.

2. **Generations (`50` vs `100` vs `200`):**
   - Increasing generations from `50` to `200` produced steady fitness gains on all datasets, with the largest relative gains on Medium (`854.99` best) and Large (`412.54` best).

3. **Population Size (`20` vs `50` vs `100`):**
   - `pop=50` was sufficient to reach `961.54` (0 hard, 0 soft violations) on Small.
   - `pop=100` was required to achieve the best fitness on Medium (`854.99`) and Large (`412.54`) due to the larger search space.

4. **Crossover Rate (`0.70` vs `0.80` vs `0.90`):**
   - `0.70`–`0.80` paired with `mut=0.01` and `gen=200` produced the top configurations across all three dataset sizes.

---

## Comparison with Greedy Baseline

| Dataset | Baseline Fitness | Best GA Fitness | Improvement |
|---|---|---|---|
| Small | 297.62 | 961.54 | **+223.1%** |
| Medium | 161.46 | 854.99 | **+429.5%** |
| Large | 84.80 | 412.54 | **+386.5%** |

While the Greedy Baseline is deterministic and executes in 7–31 ms with 0 hard violations, it does not optimize soft constraints (gaps, faculty balance, room capacity fit, weekday distribution). The M2 Multi-Objective GA cuts soft penalties by **98.3%** on Small (`590.0 -> 10.0`), **96.7%** on Medium (`1298.4 -> 42.4`), and **86.8%** on Large (`2698.0 -> 356.0`).

---

## Recommended Configurations

- **Interactive / Fast Web UI Default:** `population_size=50, generations=100, mutation_rate=0.01, crossover_rate=0.80`
- **Maximum Quality (Small):** `population_size=50, generations=200, mutation_rate=0.01, crossover_rate=0.70`
- **Maximum Quality (Medium / Large):** `population_size=100, generations=200, mutation_rate=0.01, crossover_rate=0.70–0.80`

---

## Experiment Artifacts

| File | Description |
|---|---|
| `experiments/small_dataset_results.csv` | 81 rows, all metrics for Small dataset |
| `experiments/medium_dataset_results.csv` | 81 rows, all metrics for Medium dataset |
| `experiments/large_dataset_results.csv` | 81 rows, all metrics for Large dataset |
| `experiments/ga_comparison.csv` | Summary: Baseline vs Best GA vs Mean GA |
| `results/charts/convergence_comparison.png` | Mean fitness vs generations across datasets |
| `results/charts/ga_parameter_impact.png` | 2×2 sensitivity grid for all 4 parameters |
| `results/charts/dataset_scaling_comparison.png` | Baseline vs Best GA comparison |
| `results/charts/runtime_vs_fitness_tradeoff.png` | Execution time vs fitness scatter |
