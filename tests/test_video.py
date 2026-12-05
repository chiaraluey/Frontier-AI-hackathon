"""Check the source-backed evidence and the live footage in the Margin demo."""

import json
from urllib.parse import urljoin
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

from video.render import local_server, new_capture_page


def test_demo_evidence_comes_from_recorded_runs():
    with local_server() as url:
        with urlopen(urljoin(url, "evidence.json")) as response:
            data = json.load(response)

    assert data["rule"] == "text-cut-off"
    assert data["method"] == {
        "sampleDeals": 8, "models": 3, "conditions": 8,
        "viewports": ["desktop", "tablet", "phone"], "designs": 10, "viewsPerDesign": 24,
    }
    assert {name: [r["passes"] for r in series] for name, series in data["pilot"].items()} == {
        "GPT-5.2": [16, 23, 23, 20], "Muse Spark Open": [0, 21, 24], "Ergo 1.0": [0, 0, 21],
    }
    assert {r["name"]: next((n for n, broke in zip(r["levels"], r["breaks"]) if broke), None)
            for r in data["stress"]} == {
        "Fragile reference": 40, "Robust reference": None, "Muse · initial": 80, "Muse · round 2": None,
    }
    assert [
        (run["model"], run["single_try_heldout"], run["mean_heldout"], run["checker_pick_heldout"])
        for run in data["best"]
    ] == [
        ("openai/gpt-oss-20b", .5, .323, .75),
        ("openai/gpt-oss-120b", 1.0, .594, .5),
    ]
    assert data["validity"]["caught"] == data["validity"]["planted"] == 9
    assert (data["validity"]["falseAlarms"], data["validity"]["cleanTests"]) == (0, 18)
    assert (data["validity"]["agreed"], data["validity"]["labeled"]) == (17, 24)
    assert data["validity"]["same"] == data["validity"]["regraded"] == 81


def test_demo_shows_real_data_swapping_and_the_model_revision():
    def amount_visible(frame):
        return frame.evaluate("""el => {
          const doc = el.contentDocument;
          const tableRight = doc.querySelector('#desktopTableWrap').getBoundingClientRect().right;
          return doc.querySelector('th:nth-child(4)').getBoundingClientRect().right <= tableRight;
        }""")

    with local_server() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 640, "height": 360})
        page.goto(url)
        page.wait_for_function("window.filmReady || window.filmError")
        assert page.evaluate("window.filmReady"), page.evaluate("window.filmError")

        page.evaluate("window.seek(20)")
        assert page.locator("#data-state").text_content() == "Tidy sample"
        assert amount_visible(page.locator("#sample-model"))
        assert "Built to survive messy CRM exports" in page.frame_locator("#sample-model").locator(".subtitle").inner_text()

        page.evaluate("window.seek(28)")
        assert page.locator("#data-state").text_content() == "Real GLEIF names"
        assert page.locator("#clip-box").inner_text() == "text-cut-off"
        assert not amount_visible(page.locator("#real-model"))

        page.evaluate("window.seek(32)")
        assert not amount_visible(page.locator("#fixed-model"))
        page.evaluate("window.seek(38)")
        assert amount_visible(page.locator("#fixed-model"))
        assert page.frame_locator("#fixed-model").locator(".cell-amount").first.inner_text() == "$90,000"


def test_capture_uses_utc_dates_on_west_coast_host(monkeypatch):
    monkeypatch.setenv("TZ", "America/Los_Angeles")
    with local_server() as url, sync_playwright() as playwright:
        page = new_capture_page(playwright.chromium.launch())
        page.goto(url)
        page.wait_for_function("window.filmReady || window.filmError")
        assert page.evaluate("window.filmReady"), page.evaluate("window.filmError")
        assert page.evaluate("navigator.language") == "en-US"
        assert page.frame_locator("#fixed-model").locator(".cell-close").first.inner_text() == "Jan 15, 2027"


def test_best_of_n_scene_shows_both_pilot_outcomes():
    with local_server() as url, sync_playwright() as playwright:
        page = new_capture_page(playwright.chromium.launch())
        page.goto(url)
        page.wait_for_function("window.filmReady || window.filmError")
        assert page.evaluate("window.filmReady"), page.evaluate("window.filmError")
        page.evaluate("window.seek(57.7)")
        assert page.get_by_role("heading", name="Mixed pilot evidence: helped 20b, hurt 120b").is_visible()
        assert page.locator(".best .pane-header b").all_text_contents() == ["GPT-OSS-20B · Modal", "GPT-OSS-120B · Modal"]
        assert page.locator(".best .value").all_text_contents() == ["50%", "32%", "75%", "100%", "59.4%", "50%"]
        assert page.locator(".best .pick.green .value").inner_text() == "75%"
        assert page.locator(".best .pick.red .value").inner_text() == "50%"


def test_research_cut_exposes_method_stress_sweep_and_validity():
    with local_server() as url, sync_playwright() as playwright:
        page = new_capture_page(playwright.chromium.launch())
        page.goto(url)
        page.wait_for_function("window.filmReady || window.filmError")
        assert page.evaluate("window.filmReady"), page.evaluate("window.filmError")
        page.evaluate("window.seek(14)")
        assert page.get_by_role("heading", name="Same HTML. Different data.").is_visible()
        assert page.locator(".method-counts strong").all_text_contents() == ["3", "8", "3", "24"]
        page.evaluate("window.seek(49)")
        assert page.get_by_role("img", name="Fragile reference: first break at 40 characters").is_visible()
        assert page.get_by_role("img", name="Robust reference: no break through 300 characters").is_visible()
        page.evaluate("window.seek(67)")
        assert page.locator(".validity-grid h3").all_text_contents() == ["9/9", "0/18", "17/24", "81/81"]
