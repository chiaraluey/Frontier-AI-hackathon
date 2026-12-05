from pathlib import Path
import sys

import pytest
from playwright.sync_api import sync_playwright

from realdata import stress


def test_sweep_rejects_duplicate_output_rounds(tmp_path):
    output = tmp_path / "out"
    with pytest.raises(ValueError, match="distinct parent directory name and round number"):
        stress.run_sweep([tmp_path / "round_1.html", tmp_path / "round_01.html"], output)
    assert not output.exists()


def test_cli_requires_explicit_output(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["stress", "round_0.html"])
    with pytest.raises(SystemExit) as exc:
        stress.main()
    assert exc.value.code == 2
    assert "the following arguments are required: --out" in capsys.readouterr().err


def test_breaks_compare_to_axis_base_but_never_excuse_truth_errors():
    curve = stress.summarize_axis([
        {"value": 1280, "layout": {"low-contrast": 1}, "truth": {"wrong-order": 1}},
        {"value": 768, "layout": {"low-contrast": 3}, "truth": {}},
        {"value": 375, "layout": {"text-overlaps": 1}, "truth": {}},
    ])

    assert curve["base"] == curve["first_break"] == 1280
    assert [p["break"] for p in curve["points"]] == [True, False, True]
    assert curve["points"][2]["new_layout"] == ["text-overlaps"]
    assert curve["yield"] == 1 / 3


def test_fragile_reference_breaks_on_long_names(monkeypatch):
    monkeypatch.setattr(stress, "NAME_LENGTHS", [10, 300])
    refs = Path(__file__).resolve().parents[1] / "realdata" / "refs"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            curves = [
                stress.measure_axis(browser, (refs / f"pipeline_{name}.html").read_text(),
                                    "name_length", "desktop")
                for name in ("robust", "fragile")
            ]
        finally:
            browser.close()

    assert [curve["first_break"] for curve in curves] == [None, 300]
    assert [curve["yield"] for curve in curves] == [1.0, 0.5]
