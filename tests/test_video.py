"""Smoke tests for the Margin demo and the reported pilot data."""

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

from video.render import local_server


ROOT = Path(__file__).resolve().parents[1]


def test_demo_pilot_bars_match_saved_results():
    data = json.loads((ROOT / "video" / "data.json").read_text())
    dirs = {"GPT-5.2": "pipeline_openai_gpt-5.2", "Muse Spark Open": "pipeline_meta_muse-spark-open"}
    for series in data["pilot"]["series"]:
        source = ROOT / "results" / "design_pilot" / dirs[series["name"]]
        for r, passed in enumerate(series["passes"]):
            result = json.loads((source / f"round_{r}.json").read_text())
            views = [cell for cell in result["cells"] if cell["dataset"] != "sample"]
            assert len(views) == data["pilot"]["views"]
            assert passed == sum(not (cell["layout"] or cell["truth"]) for cell in views)


def test_demo_seek_shows_tablet_failure_and_labels_illustrative_curve():
    curve = json.loads((ROOT / "video" / "data.json").read_text())["stressCurve"]
    with local_server() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 640, "height": 360})
        page.goto(url)
        page.wait_for_function("window.filmReady || window.filmError")
        assert page.evaluate("window.filmReady"), page.evaluate("window.filmError")

        page.evaluate("window.seek(13.8)")
        assert "CLIENT SAMPLE" in page.locator("#reveal-state").inner_text()
        assert page.locator("#sample-boxes").evaluate("el => getComputedStyle(el).opacity") == "1"

        page.evaluate("window.seek(21.4)")
        assert "REAL COMPANY NAMES" in page.locator("#reveal-state").inner_text()
        assert page.locator("#clip-edge").evaluate("el => getComputedStyle(el).opacity") == "1"
        assert "738" in page.locator("#failure").inner_text()
        assert "1,063" in page.locator("#failure").inner_text()

        page.evaluate("window.seek(67)")
        label = "ILLUSTRATIVE" if curve["illustrative"] else "MEASURED"
        assert page.locator("#scene-curve .pill").inner_text() == label
        assert page.locator(".status-label").inner_text() == curve["status"].upper()


def test_demo_shows_breakpoint_when_sweep_ends_at_first_failure():
    data = json.loads((ROOT / "video" / "data.json").read_text())
    data["stressCurve"].update(
        illustrative=False, status="Measured sweep",
        points=[[10, 0], [100, 0], [132, 2]], breakAt=132,
    )
    with local_server() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.route("**/data.json", lambda route: route.fulfill(json=data))
        page.goto(url)
        page.wait_for_function("window.filmReady")

        page.evaluate("window.seek(66)")
        assert page.locator("#curve-value").inner_text() == "—"

        page.evaluate("window.seek(68.2)")
        assert page.locator("#curveplot g[opacity]").get_attribute("opacity") == "1"
        assert page.locator("#curve-value").inner_text() == "132 chars"
