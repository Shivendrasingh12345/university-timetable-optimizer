# Phase 3 Automated Test Report — UniOptima AI

## Backend Test Suite (`pytest`)
**Command:**
```bash
python -m pytest backend/tests/unit backend/tests/integration backend/tests/test_phase1_production_foundation.py backend/tests/test_phase3_smart_scheduling.py -v
```
- **Total Tests Executed:** 23
- **Passed:** 23
- **Failed:** 0
- **Execution Time:** 16.23s

### Phase 3 Tests (`backend/tests/test_phase3_smart_scheduling.py` — 5/5 passed)
1. `test_edit_assignment_conflict_rejection_optimistic_lock_and_undo_redo`: Verifies optimistic locking (`409` on stale version), lunch-break conflict rejection (`409`), valid move, Undo, and Redo.
2. `test_timetable_locking_prevents_modification_and_preserves_in_incremental_opt`: Verifies locked assignment edit rejection (`409`), lock preservation during incremental optimization, and unlock.
3. `test_faculty_leave_substitute_recommendation_and_notification`: Verifies faculty leave submission, ranked substitute recommendation (`F2`), admin approval triggering rescheduling proposal, and in-app notification delivery.
4. `test_room_unavailability_rescheduling_proposal_and_approval`: Verifies room maintenance marking, structured conflict detection blocking publish (`can_publish: False`), automatic rescheduling proposal, and atomic approval creating `v2`.
5. `test_calendar_templates_and_recommendations`: Verifies academic calendar holiday creation, scheduling template creation, and smart recommendations endpoint.

## Frontend Build & Tests
- **Production Build (`npm.cmd run build`)**: Passed (`tsc` 0 errors + Vite code-split bundle).
- **Vitest (`npm.cmd test`)**: **4 passed, 0 failed**.
