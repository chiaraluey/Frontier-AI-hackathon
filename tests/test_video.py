"""Check the physics film against the saved simulation reports and figures."""

import json
from urllib.parse import urljoin
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

from video import render
from video.evidence import load_leaderboard


def test_physics_evidence_comes_from_saved_simulations():
    with render.local_server() as url:
        with urlopen(urljoin(url, "evidence.json")) as response:
            data = json.load(response)
        with urlopen(urljoin(url, "figures/fragile-lean4x.png")) as response:
            assert response.read(8) == b"\x89PNG\r\n\x1a\n"

    thin = data["designs"]["fragile"]["cases"]
    gusseted = data["designs"]["robust"]["cases"]
    assert thin["nominal"]["pass"] and gusseted["nominal"]["pass"]
    assert thin["lean2x"]["tip_deflection_mm"] == 3.65
    assert thin["lean2x"]["sf_ok"] and not thin["lean2x"]["deflection_ok"]
    assert thin["lean4x"]["peak_vm_mpa"] == 42.352
    assert thin["lean4x"]["min_sf"] == 1.18 and not thin["lean4x"]["sf_ok"]
    assert thin["hot40"]["tip_deflection_mm"] == 3.042
    assert thin["hot40"]["sf_ok"] and not thin["hot40"]["deflection_ok"]
    assert all(case["pass"] for case in gusseted.values())
    assert [r["delta_err"] for r in data["validation"]] == [.0264, .0459, .0548]
    assert [r["sigma_err"] for r in data["validation"]] == [-.029, -.0949, -.0105]
    assert data["suiteCounts"]["tasks"] == 4 and data["suiteCounts"]["held_out_cases"] == 21
    assert all(r["nominalPass"] and not r["passed"] for r in data["examples"].values())


def test_physics_timeline_shows_real_heatmaps_and_validation():
    with render.local_server() as url, sync_playwright() as playwright:
        page = render.new_capture_page(playwright.chromium.launch())
        page.goto(url)
        page.wait_for_function("window.filmReady || window.filmError")
        assert page.evaluate("window.filmReady"), page.evaluate("window.filmError")
        goal = "Where AI designs break."
        subline = "We test where the physics in AI-generated designs breaks down."
        assert page.locator("#scene-hook").get_by_role("heading", name=goal, exact=True).is_visible()
        assert page.locator("#scene-hook").get_by_text(subline, exact=True).is_visible()

        page.evaluate("window.seek(12)")
        protocol = page.locator("#scene-eval")
        assert protocol.get_by_role("heading", name="The eval.").is_visible()
        assert protocol.locator("article").count() == 3
        assert protocol.get_by_text("Stress ≤ allowable", exact=False).is_visible()
        assert protocol.get_by_role("heading", name="Find what breaks.").is_visible()
        assert page.locator("#captions").inner_text() == "Survival = share of held-out cases that pass every applicable check."

        page.evaluate("window.seek(20)")
        assert page.locator("#scene-brief").is_visible()
        assert page.locator("#scene-brief img").count() == 2
        assert page.locator("#scene-brief .pane-header .green").all_text_contents() == ["Pass", "Pass"]

        page.evaluate("window.seek(26.5)")
        scan_start = page.locator(".load-stage.active .heatmap-image").first
        initial_clip = scan_start.evaluate("el => el.style.clipPath")
        page.evaluate("window.seek(28.6)")
        assert scan_start.evaluate("el => el.style.clipPath") != initial_clip
        stage = page.locator(".load-stage.active")
        assert stage.get_attribute("data-case") == "lean4x"
        assert stage.get_by_text("Breakdown 1 / Stress and deflection · 4× tip load").is_visible()
        thin = stage.locator('[data-design="fragile"]')
        assert thin.locator("img").get_attribute("src") == "/figures/fragile-lean4x.png"
        assert thin.locator(".hotspot").is_visible()
        assert thin.locator(".metrics strong").all_text_contents() == ["42.4 MPa", "1.18", "7.30 mm"]

        page.evaluate("window.seek(31.5)")
        assert stage.locator(".failure-detail").is_visible()
        assert stage.locator(".failure-reading strong").all_text_contents() == ["42.4 MPa", "25 MPa"]

        page.evaluate("window.seek(37)")
        assert stage.get_attribute("data-case") == "hot40"
        assert not stage.locator(".hotspot").count()
        assert stage.locator('[data-design="fragile"] .pane-header .red').inner_text() == "DEFLECTION FAILS"

        page.evaluate("window.seek(44)")
        assert page.locator("#scene-suite h3").all_text_contents() == [
            "Anchor pullout", "Tipping under a tap", "Member buckling"
        ]
        assert page.locator("#scene-suite .pane-header .mono").all_text_contents() == [
            "Breakdown 2", "Breakdown 3", "Breakdown 4"
        ]
        assert page.locator("#scene-suite img").count() == 3

        page.evaluate("window.seek(53)")
        assert page.get_by_role("heading", name="Does FEM agree with beam theory?").is_visible()
        assert page.locator("#scene-validity tbody tr").count() == 3

        page.evaluate("window.seek(100)")
        assert page.locator("#scene-end").get_by_role("heading", name=goal, exact=True).is_visible()
        assert page.locator("#scene-end").get_by_text(subline, exact=True).is_visible()


def test_leaderboard_is_optional_and_ranked_from_summary_files(tmp_path, monkeypatch):
    (tmp_path / "model-a").mkdir()
    (tmp_path / "model-b").mkdir()
    (tmp_path / "model-a" / "summary.json").write_text('{"model":"Model A","survival":0.25}')
    (tmp_path / "model-b" / "summary.json").write_text('{"model":"Model B","survival":0.75}')
    rows = load_leaderboard("*/summary.json", tmp_path)
    assert [(r["model"], r["survival"]) for r in rows] == [("Model B", .75), ("Model A", .25)]

    monkeypatch.setattr(render, "load_evidence", lambda _: {"leaderboard": []})
    data, _ = render.load_film()
    assert "board" not in [scene["id"] for scene in data["scenes"]]
    assert sum(scene["seconds"] for scene in data["scenes"]) == 60

    monkeypatch.setattr(render, "load_evidence", lambda _: {"leaderboard": rows})
    data, _ = render.load_film()
    assert data["scenes"][-2]["id"] == "board"
