# SC05 M1 Capstone: Step-1 Project Formulation & Scope

## 1. Problem Statement
University Timetabling is a classic **NP-hard combinatorial optimization problem**. The objective is to assign university teaching events (courses, lectures, practical labs) to specific physical resources (rooms/labs) and discrete temporal intervals (timeslots) over a weekly academic cycle (Monday to Friday), such that:
1. **All Hard Constraints are strictly satisfied** (ensuring zero scheduling clashes and a physically realizable timetable).
2. **Soft Constraints are optimized** (maximizing student and faculty convenience, minimizing wasted room capacity, and eliminating fragmented idle gaps).

---

## 2. Mathematical Formulation & Domain Entities

### Sets and Indices
- $C = \{c_1, c_2, \dots, c_n\}$: Set of all courses to be scheduled.
- $R = \{r_1, r_2, \dots, r_m\}$: Set of available classrooms and specialized laboratories.
- $T = \{t_1, t_2, \dots, t_k\}$: Set of available timeslots across the academic week.
- $F = \{f_1, f_2, \dots, f_p\}$: Set of instructors / faculty members.
- $S = \{s_1, s_2, \dots, s_q\}$: Set of student sections / cohorts.

### Decision Variable
Let $X_{c, r, t} \in \{0, 1\}$ be the binary decision variable:
$$
X_{c, r, t} = \begin{cases} 
1 & \text{if course session } c \text{ is scheduled in room } r \text{ at timeslot } t \\
0 & \text{otherwise}
\end{cases}
$$

---

## 3. Constraint Definitions

### A. Hard Constraints (Must NEVER be violated: Penalty = Severe)
1. **Room Conflict (No Double-Booking):**  
   At most one course can occupy room $r$ at timeslot $t$:
   $$\forall r \in R, \forall t \in T: \quad \sum_{c \in C} X_{c, r, t} \le 1$$

2. **Faculty Conflict (No Concurrent Classes):**  
   An instructor $f$ cannot teach multiple courses at the same timeslot $t$:
   $$\forall f \in F, \forall t \in T: \quad \sum_{c \in C(f)} \sum_{r \in R} X_{c, r, t} \le 1$$

3. **Cohort Conflict (No Student Clashes):**  
   A student cohort $s$ cannot be required to attend more than one course at timeslot $t$:
   $$\forall s \in S, \forall t \in T: \quad \sum_{c \in C(s)} \sum_{r \in R} X_{c, r, t} \le 1$$

4. **Room Capacity Feasibility:**  
   The capacity of assigned room $r$ must accommodate the cohort size:
   $$\text{Capacity}(r) \ge \text{Size}(\text{Cohort}(c)) \quad \forall X_{c, r, t} = 1$$

5. **Laboratory Requirement:**  
   If course $c$ requires laboratory equipment ($\text{RequiresLab}(c) = \text{True}$), the assigned room $r$ must be a designated lab ($\text{IsLab}(r) = \text{True}$).

6. **Faculty Day Availability:**  
   Faculty member $f$ can only be assigned to timeslots falling on their designated available workdays:
   $$\text{Day}(t) \in \text{AvailableDays}(f)$$

---

### B. Soft Constraints (Preferred Optimization: Scaled Penalties)
1. **Cohort Idle/Gap Hours Minimization:**  
   Minimize fragmented schedules where students have vacant intervening hours between classes on the same day.
2. **Course Distribution:**  
   Multi-credit courses should be distributed evenly across the week rather than clustered in a single day.
3. **Room Utilization Optimization:**  
   Minimize wasted seats by assigning cohorts to rooms that match their size closely without massive excess capacity.
4. **Faculty Teaching Load Distribution:**  
   Avoid scheduling faculty for more than 3 consecutive hours in a single day.

---

## 4. Objective Fitness Function
The overall optimization objective maximizes the composite schedule fitness:
$$
\text{Fitness} = \max \left(0, 1000 - \sum \text{HardViolations} \times 200 - \sum \text{SoftPenalties} \times 0.5 \right)
$$
A completely valid, conflict-free timetable achieves 0 hard violations and reaches high fitness scores ($\ge 850$).

---

## 5. Milestone 1 Deliverables Checklist
- [x] Comprehensive domain models (Courses, Rooms, Faculty, Cohorts, Timeslots).
- [x] Standardized benchmark dataset in CSV format with realistic constraints.
- [x] Deterministic Greedy Baseline Scheduler (Degree / Most Constrained Variable heuristic).
- [x] Metaheuristic Genetic Algorithm Optimizer (Tournament selection, uniform crossover, mutation, elitism).
- [x] Unified Hard & Soft Constraint Validator with penalty tracking.
- [x] FastAPI REST endpoints for data ingestion, baseline scheduling, GA optimization, and live comparison.
- [x] Interactive modern Vanilla JS + CSS responsive dashboard with timetable matrix and convergence tracking.
- [x] Comprehensive automated test suite with Pytest.

---

## 6. Team Members & Responsibilities

| Team Member | Role | Specific Responsibilities |
|---|---|---|
| **Shivendra Singh** | Team Leader & Baseline Scheduler | Project coordination and task distribution; implementing the baseline scheduling algorithm (`backend/app/services/baseline_scheduler.py`); integration and overall project progress. |
| **Saurabh Kumar** | Dataset & Data Validation | Preparing and maintaining CSV datasets (`courses.csv`, `rooms.csv`, `faculty.csv`, `cohorts.csv`, `timeslots.csv`); checking data quality and consistency; validating course, faculty, room, and cohort information. |
| **Vishakha Saini** | Constraint Definition & Validator | Defining hard and soft scheduling constraints in `docs/STEP-1.md`; implementing constraint validation (`backend/app/validators/constraint_validator.py`); checking invalid assignments and constraint violations. |
| **Rounak Pal** | Testing, Integration & Documentation | Preparing and executing test cases (`backend/tests/`, `docs/step1-test-cases.md`); collecting valid and invalid validation evidence (`docs/evidence/step1/`); maintaining project documentation and testing records. |
