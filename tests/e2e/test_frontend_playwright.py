"""
Playwright End-to-End Frontend Test Suite for University Timetable Optimizer.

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


def test_frontend_dashboard_end_to_end():
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    console_errors = []
    failed_assets = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1366, "height": 860})

        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on(
            "response",
            lambda resp: failed_assets.append((resp.url, resp.status))
            if resp.status >= 400 and "/static/" in resp.url
            else None,
        )

        # 1. Load Dashboard Overview
        page.goto(f"{BASE_URL}/static/index.html", wait_until="networkidle")
        page.wait_for_function("document.getElementById('kpiTotalCourses').textContent !== '--'", timeout=15000)

        assert page.locator("#apiStatusLabel").inner_text() == "Backend API Connected"
        assert int(page.locator("#kpiTotalCourses").inner_text()) > 0
        assert int(page.locator("#kpiScheduledClasses").inner_text()) > 0
        page.screenshot(path=str(SCREENSHOT_DIR / "e2e_01_dashboard_overview.png"), full_page=True)

        # 2. Switch Dataset
        page.select_option("#topbarDatasetSelect", "medium")
        page.wait_for_function("document.getElementById('kpiTotalCourses').textContent === '32'", timeout=15000)
        page.select_option("#topbarDatasetSelect", "default")
        page.wait_for_function("document.getElementById('kpiTotalCourses').textContent === '16'", timeout=15000)

        # 3. Generate Greedy & Navigate to Weekly Timetable
        page.click("#dashRunGreedyBtn")
        page.wait_for_selector("#view-timetable.active", timeout=15000)
        assert page.locator("#timetableBody .class-card").count() > 0
        page.screenshot(path=str(SCREENSHOT_DIR / "e2e_02_weekly_timetable.png"), full_page=True)

        # 4. Test Faculty, Classroom, and Cohort Filters
        initial_count = page.locator("#timetableBody .class-card").count()
        fac_options = page.locator("#facultyFilter option").all()
        if len(fac_options) > 1:
            page.select_option("#facultyFilter", fac_options[1].get_attribute("value"))
            page.wait_for_timeout(400)
            assert page.locator("#timetableBody .class-card").count() < initial_count
        page.click("#clearFiltersBtn")
        page.wait_for_timeout(400)

        # 5. Optimize GA
        page.click("#topRunGaBtn")
        page.wait_for_function("document.getElementById('loadingOverlay').classList.contains('active') === false", timeout=30000)

        # 6. Analytics Dashboard
        page.click("#navAnalyticsBtn")
        page.wait_for_selector("#view-analytics.active", timeout=10000)
        page.wait_for_function("document.getElementById('akpiScheduledVal').textContent !== '--'", timeout=10000)
        page.screenshot(path=str(SCREENSHOT_DIR / "e2e_03_analytics_dashboard.png"), full_page=True)

        # 7. Optimization Results & Dataset Views
        page.click("#navResultsBtn")
        page.wait_for_selector("#view-results.active", timeout=10000)
        page.click("#navDatasetBtn")
        page.wait_for_selector("#view-dataset.active", timeout=10000)

        browser.close()

    assert failed_assets == [], f"Failed static assets: {failed_assets}"
    assert console_errors == [], f"Unexpected browser console errors: {console_errors}"
