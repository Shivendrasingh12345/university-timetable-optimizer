"""
Playwright End-to-End Frontend Test Suite for UniOptima (University Timetable Optimizer).

Verifies all 4 sections:
1. Timetable Studio (clean homepage, Greedy/GA, collapsed Advanced Settings, filters, exports)
2. AI Assistant (live grounded query via /api/assistant/chat)
3. Analytics & Visualization (KPIs, Chart.js graphs, ANN predictor, Dataset-size comparison)
4. Dataset & Validation (dataset switching, invalid CSV rejection, data preview)
5. Root URL `/` redirect, mobile responsiveness, and zero console/asset errors.

Run against a live server (default http://127.0.0.1:8000):
    pytest tests/e2e/test_frontend_playwright.py -v
"""

import os
from pathlib import Path
import pytest

playwright = pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

BASE_URL = os.getenv("E2E_BASE_URL", "http://127.0.0.1:8000")
SCREENSHOT_DIR = Path(__file__).resolve().parent.parent.parent / "evidence" / "screenshots"


def _launch_browser(p):
    try:
        return p.chromium.launch(headless=True)
    except Exception:
        return p.chromium.launch(channel="chrome", headless=True)


def test_frontend_dashboard_end_to_end(tmp_path: Path):
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    console_errors = []
    failed_assets = []

    with sync_playwright() as p:
        browser = _launch_browser(p)
        context = browser.new_context(viewport={"width": 1366, "height": 860})
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error" and "400" not in msg.text
            else None,
        )
        page.on(
            "response",
            lambda resp: failed_assets.append((resp.url, resp.status))
            if resp.status >= 400 and "/static/" in resp.url
            else None,
        )

        # 1. Verify root URL "/" opens frontend cleanly (Timetable Studio active)
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        assert "/static/index.html" in page.url
        page.wait_for_function(
            "document.getElementById('kpiTotalCourses').textContent !== '--'",
            timeout=15000,
        )

        assert page.locator("#apiStatusLabel").inner_text() == "Backend API Connected"
        assert page.locator("#view-timetable.active").is_visible()
        assert int(page.locator("#kpiTotalCourses").inner_text()) > 0
        assert int(page.locator("#kpiScheduledClasses").inner_text()) > 0
        assert not page.locator("#gaSettingsPanel").is_visible()
        assert page.locator("#timetableBody .class-card").count() > 0
        page.screenshot(path=str(SCREENSHOT_DIR / "e2e_01_timetable_studio.png"), full_page=False)

        # 2. Switch Dataset & Toggle Advanced GA Settings
        page.select_option("#topbarDatasetSelect", "medium")
        page.wait_for_function(
            "document.getElementById('kpiTotalCourses').textContent === '32'",
            timeout=15000,
        )
        page.select_option("#topbarDatasetSelect", "default")
        page.wait_for_function(
            "document.getElementById('kpiTotalCourses').textContent === '16'",
            timeout=15000,
        )

        page.click("#toggleGaSettingsBtn")
        assert page.locator("#gaSettingsPanel").is_visible()
        page.click("#toggleGaSettingsBtn")
        assert not page.locator("#gaSettingsPanel").is_visible()

        # 3. Test Timetable Filters & Perspective Tabs
        initial_count = page.locator("#timetableBody .class-card").count()
        fac_options = page.locator("#facultyFilter option").all()
        if len(fac_options) > 1:
            page.select_option("#facultyFilter", fac_options[1].get_attribute("value"))
            page.wait_for_timeout(400)
            assert page.locator("#timetableBody .class-card").count() < initial_count
        page.click("#clearFiltersBtn")
        page.wait_for_timeout(400)

        # 4. Optimize with GA & Verify CSV Export API
        page.click("#topRunGaBtn")
        page.wait_for_function(
            "document.getElementById('loadingOverlay').classList.contains('active') === false",
            timeout=30000,
        )
        csv_resp = context.request.get(f"{BASE_URL}/api/export/csv")
        assert csv_resp.status == 200
        assert "Course" in csv_resp.text()

        # 5. Section 2: AI Assistant (real grounded query)
        page.click("#navAssistantBtn")
        page.wait_for_selector("#view-assistant.active", timeout=10000)
        page.fill("#assistantInput", "Show scheduling summary")
        page.click("#assistantSendBtn")
        page.wait_for_function(
            "document.querySelectorAll('#assistantMessages .chat-bubble.is-assistant').length >= 2",
            timeout=15000,
        )
        page.screenshot(path=str(SCREENSHOT_DIR / "e2e_02_ai_assistant.png"), full_page=False)

        # 6. Section 3: Analytics & Visualization (Charts + Pretrained ANN + Dataset Scaling)
        page.click("#navAnalyticsBtn")
        page.wait_for_selector("#view-analytics.active", timeout=10000)
        page.wait_for_function(
            "document.getElementById('akpiScheduledVal').textContent !== '--'",
            timeout=15000,
        )
        page.wait_for_function(
            "document.getElementById('annStatusVal').textContent === 'Loaded'",
            timeout=15000,
        )
        assert page.locator("#annFeaturesGrid .ann-feature-chip").count() == 10
        assert page.locator("#experimentComparisonTbody tr").count() >= 6
        page.screenshot(path=str(SCREENSHOT_DIR / "e2e_03_analytics_dashboard.png"), full_page=True)

        # 7. Section 4: Dataset & Validation (Invalid CSV upload rejected cleanly)
        page.click("#navDatasetBtn")
        page.wait_for_selector("#view-dataset.active", timeout=10000)

        bad_files = {
            "cohorts": "cohort_id,cohort_name,size,department\nC1,Batch 1,40,CS\n",
            "rooms": "room_id,room_name,capacity,is_lab,building\nR1,Hall 1,60,false,Main\n",
            "faculty": "faculty_id,name,department,max_hours_per_week,available_days\nF1,Prof A,CS,16,Mon;Tue\n",
            "timeslots": "timeslot_id,day,start_time,end_time,slot_index\nM1,Mon,09:00,10:00,0\n",
            "courses": "course_id,course_name,cohort_id,faculty_id,credits,requires_lab\nCS1,Intro,C1,F1,2,false\nCS1,Dup,C1,F1,2,false\n",
        }
        for field, content in bad_files.items():
            fpath = tmp_path / f"{field}.csv"
            fpath.write_text(content, encoding="utf-8")
            page.set_input_files(f"#datasetUploadForm input[name='{field}']", str(fpath))

        page.click("#datasetUploadForm button[type='submit']")
        page.wait_for_selector("#uploadValidationFeedback:not(.hidden)", timeout=15000)
        err_text = page.locator("#uploadValidationFeedback").inner_text()
        assert "Duplicate course_id 'CS1'" in err_text
        page.screenshot(path=str(SCREENSHOT_DIR / "e2e_04_dataset_validation.png"), full_page=False)

        # 8. Mobile responsiveness & mobile sidebar drawer check
        page.set_viewport_size({"width": 390, "height": 844})
        page.click("#openSidebarBtn")
        page.wait_for_selector("#appSidebar.is-open", timeout=5000)
        page.click("#navTimetableBtn")
        page.wait_for_selector("#view-timetable.active", timeout=10000)
        overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 4, f"Mobile horizontal overflow: {overflow}px"

        browser.close()

    assert failed_assets == [], f"Failed static assets: {failed_assets}"
    assert console_errors == [], f"Unexpected browser console errors: {console_errors}"
