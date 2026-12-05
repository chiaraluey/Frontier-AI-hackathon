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
    assert [r["passes"] for r in data["pilot"]["gpt"]] == [16, 23, 23, 20]
    assert [r["passes"] for r in data["pilot"]["muse"]] == [0, 21, 24]
    assert [
        (run["model"], run["single_try_heldout"], run["mean_heldout"], run["checker_pick_heldout"])
        for run in data["best"]
    ] == [
        ("openai/gpt-oss-20b", .5, .323, .75),
        ("openai/gpt-oss-120b", 1.0, .594, .5),
    ]
    assert data["validity"]["caught"] == data["validity"]["planted"] == 9
    assert data["validity"]["falseAlarms"] == 0
    assert data["leaderboard"][0]["final_survival"]["mean"] == 1.0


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

        page.evaluate("window.seek(12)")
        assert page.locator("#data-state").text_content() == "Tidy sample"
        assert amount_visible(page.locator("#sample-model"))
        assert "Built to survive messy CRM exports" in page.frame_locator("#sample-model").locator(".subtitle").inner_text()

        page.evaluate("window.seek(24)")
        assert page.locator("#data-state").text_content() == "Real GLEIF names"
        assert page.locator("#clip-box").inner_text() == "text-cut-off"
        assert not amount_visible(page.locator("#real-model"))

        page.evaluate("window.seek(30)")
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
