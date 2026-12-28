# Rescheduling Engine & Workflows — UniOptima AI (Phase 3)

## Disruption Workflow
1. **Disruption Recorded**: Faculty leave (`faculty_leave`), classroom/lab outage (`room_unavailable`), or academic calendar holiday/event (`holiday`, `event`).
2. **Impact Analysis**: Identifies only the sessions overlapping the disruption window.
3. **Minimal-Disruption Proposal Generation**:
   - Priority 1 (Cost 1.0): Qualified, conflict-free substitute faculty at the exact same slot & room.
   - Priority 2 (Cost 1.5): Compatible available classroom at the exact same slot.
   - Priority 3 (Cost 2.5): Open non-conflicting time slot.
   - Locked or infeasible sessions are never silently dropped — they are returned in `unresolved`.
4. **Human-in-the-Loop Approval**: Administrators review proposals and call `POST /api/v1/scheduling/reschedule/proposals/{id}/approve`.
5. **Revalidation & Atomic Commit**: Before applying, all proposed changes are revalidated against live hard constraints. On success, changes commit atomically, a new `TimetableVersionRecord` is created, and idempotent in-app notifications are dispatched.
