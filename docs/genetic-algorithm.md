# Genetic Algorithm for University Timetabling: Design & Architecture

## 1. Introduction
The **Genetic Algorithm (GA)** is an evolutionary metaheuristic designed to explore high-dimensional, constrained search spaces where exhaustive combinatorial search is intractable. Unlike the deterministic Greedy Baseline, GA evolves a diverse population of candidate timetables across successive generations using selection, crossover, and mutation operators.

---

## 2. Chromosome Encoding & Gene Structure

### Gene
Each **Gene** represents an individual teaching assignment for an atomic 1-hour course session:
$$
\text{Gene}_i = \langle \text{Course}_i, \text{RoomID}, \text{TimeslotID} \rangle
$$

### Chromosome (Individual)
A **Chromosome** is an ordered vector of $N$ genes, where $N$ is the total required credit hours across all courses:
$$
\text{Individual} = [\text{Gene}_1, \text{Gene}_2, \dots, \text{Gene}_N]
$$
By fixing the sequence of courses across all chromosomes, crossover operations exchange room and timeslot coordinates without altering course demand.

---

## 3. Evolutionary Operators

### A. Population Initialization
- Population size: $P \in [30, 100]$ individuals.
- Each gene is initialized with a domain-compatible room (enforcing lab requirements if `requires_lab == True`) and a timeslot matching faculty day availability where possible.

### B. Fitness Evaluation
Each chromosome is evaluated against hard and soft constraints:
$$
\text{Fitness} = \max \left(0, 1000 - \sum \text{HardConflicts} \times 200 - \sum \text{SoftPenalties} \times 0.5 \right)
$$
- **Hard Conflicts (-200 each):** Room double-booking, faculty overlap, cohort overlap, insufficient room capacity, lab mismatches.
- **Soft Penalties (-10 to -30 each):** Student cohort idle gap hours, daily course cramming.

### C. Selection: Tournament Selection
- Pick $k$ individuals uniformly at random from the population ($k = 3 \text{ or } 4$).
- The individual with highest fitness wins the tournament and is selected for reproduction.
- Tournament selection maintains steady selection pressure without premature convergence.

### D. Crossover: Uniform Crossover
- With crossover probability $P_c \approx 0.85$:
- For each gene index $i \in [1, N]$, randomly select the gene from either Parent 1 or Parent 2 with equal probability ($p = 0.5$).
- Produces two complementary offspring inheriting valid sub-schedules from each parent.

### E. Mutation Operator
- With mutation rate $P_m \approx 0.15$ per gene:
- Perturb the assigned room (re-selecting among compatible rooms) or re-assign to an alternative timeslot.
- Mutation preserves diversity and enables escaping local optima in the multi-modal fitness landscape.

### F. Elitism
- The top $E$ chromosomes ($E = 2$) are copied directly into the next generation without mutation or crossover.
- Guarantees monotonic non-decreasing best fitness across generations:
$$
\text{BestFitness}(g+1) \ge \text{BestFitness}(g)
$$

---

## 4. Hyperparameter Recommendations

| Parameter | Recommended Default | Search Range | Impact |
|---|---|---|---|
| `population_size` | 40 - 50 | 20 - 150 | Exploration capability vs execution time |
| `generations` | 80 - 100 | 30 - 300 | Convergence depth |
| `crossover_rate` | 0.85 | 0.70 - 0.95 | Genetic recombination rate |
| `mutation_rate` | 0.15 | 0.05 - 0.30 | Diversity preservation / local search |
| `tournament_size`| 4 | 2 - 8 | Selection intensity |
| `elitism_count` | 2 | 1 - 5 | Non-destructive evolution safeguard |

---

## 5. Comparative Strengths vs Greedy Baseline

| Dimension | Greedy Baseline Heuristic | Genetic Algorithm |
|---|---|---|
| **Optimality** | Trapped in local minima; cannot backtrack once early slots are occupied | Explores global state space; escapes local traps |
| **Execution Speed** | Ultra-fast ($< 5\text{ ms}$) | Fast to moderate ($100 - 800\text{ ms}$) |
| **Soft Constraint Quality** | Moderate; struggles to minimize multi-day gaps | High; optimizes student idle hours and room capacity |
| **Adaptability** | Rigid hard-coded sorting priorities | Flexible objective function weighting |
