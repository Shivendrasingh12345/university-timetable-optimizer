# Greedy Baseline Heuristic: Pseudocode & Complexity Analysis

## 1. Overview
The **Greedy Baseline Scheduler** serves as the deterministic benchmark for the University Timetable Optimizer. It establishes a baseline performance floor against which stochastic metaheuristic approaches (such as Genetic Algorithms) are evaluated.

It employs the **Most Constrained Variable First (MCVF)** / **Largest Degree First** heuristic common in graph coloring and constraint satisfaction problems (CSP).

---

## 2. Heuristic Rationale
Courses with tightest constraints are the hardest to schedule without clashing. If left until late in the scheduling pass, available feasible slots will already be saturated. Therefore, the algorithm sorts sessions using a priority tuple:
1. `requires_lab == True` prioritized over lecture rooms.
2. `cohort_size` descending (larger classes have fewer feasible rooms).
3. `faculty_availability` ascending (instructors available on fewer days have narrower slot options).

---

## 3. Algorithm Pseudocode

```text
Algorithm: GreedyBaselineScheduler(Dataset)
Input:
    Dataset: {Courses C, Rooms R, Faculty F, Timeslots T, Cohorts S}
Output:
    Schedule: List of Assignments (Course, Room, Timeslot)
    Metrics: Feasibility, Fitness, Runtime

Begin
    // Step 1: Expand multi-credit courses into atomic 1-hour sessions
    Sessions ← []
    For each course in C:
        For credit ← 1 to course.credits:
            Sessions.append(course)
        End For
    End For

    // Step 2: Sort sessions by constraint difficulty (MCVF)
    Sort Sessions by:
        1. requires_lab (DESC)
        2. cohort_size (DESC)
        3. len(faculty.available_days) (ASC)

    // Step 3: Initialize occupancy sets for O(1) conflict lookups
    RoomSlotOccupied ← Set()
    FacultySlotOccupied ← Set()
    CohortSlotOccupied ← Set()
    Assignments ← []

    // Step 4: Greedy Assignment Loop
    For each course_session in Sessions:
        best_assignment ← None
        min_penalty ← ∞

        For each timeslot in T (ordered by slot_index):
            // Check faculty day availability
            If timeslot.day NOT in course_session.faculty.available_days:
                Continue
            End If

            For each room in R:
                // Check lab compatibility
                If course_session.requires_lab AND NOT room.is_lab:
                    Continue
                End If

                // Check capacity
                If room.capacity < course_session.cohort.size:
                    Continue
                End If

                // Compute penalty
                penalty ← 0
                If (room.id, timeslot.id) in RoomSlotOccupied:
                    penalty ← penalty + 500
                If (course_session.faculty_id, timeslot.id) in FacultySlotOccupied:
                    penalty ← penalty + 500
                If (course_session.cohort_id, timeslot.id) in CohortSlotOccupied:
                    penalty ← penalty + 500

                // Soft penalty: room capacity snugness
                penalty ← penalty + Max(0, room.capacity - cohort.size) * 0.1

                If penalty < min_penalty:
                    min_penalty ← penalty
                    best_assignment ← CreateAssignment(course_session, room, timeslot)
                    If penalty == 0:
                        Break inner loops // Perfect clash-free match found
                    End If
                End If
            End For
            If best_assignment is not None and min_penalty == 0:
                Break
            End If
        End For

        // Register assignment and update state
        Assignments.append(best_assignment)
        RoomSlotOccupied.add(best_assignment.room_id, best_assignment.timeslot_id)
        FacultySlotOccupied.add(best_assignment.faculty_id, best_assignment.timeslot_id)
        CohortSlotOccupied.add(best_assignment.cohort_id, best_assignment.timeslot_id)
    End For

    // Step 5: Validate and compute metrics
    Violations, Metrics ← ValidateConstraints(Assignments, Dataset)
    Return ScheduleResult(Assignments, Metrics, Violations)
End
```

---

## 4. Complexity Analysis

- **Total Sessions ($N$):** $\sum_{c \in C} \text{credits}(c)$.
- **Number of Rooms ($M$):** $|R|$.
- **Number of Timeslots ($K$):** $|T|$.

### Time Complexity
1. **Expansion & Sorting:** $O(N \log N)$
2. **Greedy Matching:** For each session ($N$), we examine up to $K$ timeslots and $M$ rooms:
   - Feasibility checks and hash table lookups take $O(1)$ time.
   - Worst-case time: $O(N \times K \times M)$.
   - With $N \approx 50$, $K = 25$, $M = 6$, total operations $\approx 7,500$ operations (typically $< 5$ milliseconds).

### Space Complexity
- Auxiliary hash sets for `RoomSlotOccupied`, `FacultySlotOccupied`, `CohortSlotOccupied`: $O(N)$.
- Assignment storage: $O(N)$.
- Total Space Complexity: $O(N + M + K)$.
