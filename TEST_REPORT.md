# Automated Test Report — UniOptima AI (Phase 1)

## Execution Command
```bash
python -m pytest backend/tests/unit backend/tests/integration backend/tests/test_phase1_production_foundation.py -v
```

## Actual Measured Results (Python 3.13.2, Pytest 9.1.1)
- **Total Tests Executed:** 18
- **Passed:** 18
- **Failed:** 0
- **Execution Time:** 6.26s

### Breakdown
- **Unit Tests (`backend/tests/unit/test_core_unit.py`):** 6/6 passed (Greedy, GA, conflict detection, capacity/availability, dataset validation, repair & fitness).
- **Integration Tests (`backend/tests/integration/test_api_integration.py`):** 3/3 passed (health/OpenAPI, dataset upload/validation, full scheduling/filtering/analytics/exports).
- **Phase 1 Production Foundation Tests (`backend/tests/test_phase1_production_foundation.py`):** 9/9 passed:
  1. `test_public_admin_registration_blocked` (403 on public admin signup)
  2. `test_login_refresh_me_and_logout_revocation` (JWT lifecycle & token revocation)
  3. `test_password_reset_workflow` (reset token + change password)
  4. `test_rbac_enforcement_across_roles` (student/faculty/admin permissions)
  5. `test_cross_institution_isolation` (University B blocked from University A timetables)
  6. `test_timetable_lifecycle_and_version_control` (draft → under_review → approved → published, v1/v2 diff, restore)
  7. `test_csv_and_excel_import_validation` (invalid CSV preview + valid `.xlsx` commit)
  8. `test_advanced_scheduling_constraints` (overlapping intervals, duration-based workload, lunch break)
  9. `test_secured_ai_assistant_permissions_and_prompt_injection` (prompt injection blocked, admin-only confirm)
- **Frontend JavaScript Syntax Check (`node --check frontend/js/auth_ui.js frontend/js/app.js`):** Passed (exit code 0).
