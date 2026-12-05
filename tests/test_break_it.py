import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from app.export_static import export_static
from realdata.grader import AUDIT_JS


def test_exported_break_it_runs_the_live_checker(tmp_path):
    site = export_static(Path(__file__).parent / "fixtures" / "leaderboard", tmp_path / "site")
    assert 'href="break-it.html"' in (site / "index.html").read_text()
    data = json.loads((site / "break-it-data.json").read_text())
    assert len(data["pool"]) == 5000 and len(data["names"][-1]) == 300
    assert data["audit"] == AUDIT_JS
    assert set(data["designs"]) == {"robust", "fragile", "first", "final"}

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.route("https://margin.test/*", lambda route: route.fulfill(
            path=site / route.request.url.rsplit("/", 1)[-1]))
        page.goto("https://margin.test/break-it.html")
        scores = page.locator(".score strong")
        expect(scores.nth(0)).to_have_text("0")
        expect(scores.nth(1)).to_have_text("0")
        page.locator("#width").fill("375")
        expect(page.locator("iframe").first).to_have_css("width", "375px")
        expect(page.locator(".card").first).to_contain_text("Viewport width · 375 px")
        expect(page.locator(".card").nth(1).locator(".meter strong")).to_have_text("—")
        frame = page.frame_locator("iframe").first
        expect(frame.locator("canvas")).to_be_visible()
        page.locator("#overlay").uncheck()
        expect(frame.locator("canvas")).to_be_hidden()
        page.locator("#play").click()
        expect(page.locator("#phase")).to_contain_text("Viewport width")
        page.locator("#play").click()
        expect(page.locator("#play")).to_contain_text("Run stress sweep")
        browser.close()
