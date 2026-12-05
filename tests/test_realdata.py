"""Checks the checker: every layout rule gets a page with that one problem planted and a clean twin."""
import json
import unicodedata
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from realdata.grader import _summary_defects, audit_cell, grade_page, score_predictions, summarize, truth_problems
from realdata.screens import RENDER_OPTIONS, SCREENS, SUITES, V2_NEW_HELDOUT, has_amount, norm
from realdata.stress import measure_axis

PAGE = '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>body{{margin:20px;font:16px Arial;color:#111;background:#fff}}{css}</style></head><body>{body}</body></html>'
LONG = "Müller, Bauunternehmung, Gesellschaft mit beschränkter Haftung und Co., Kommanditgesellschaft"
# rule -> (css+body with the problem, css+body of the clean twin)
TWINS = {
    "page-scrolls-sideways": ((".w{width:2000px}", '<div class="w">wide</div>'), (".w{max-width:100%}", '<div class="w">wide</div>')),
    "text-cut-off": ((".c{width:90px;overflow:hidden;white-space:nowrap}", f'<div class="c">{LONG}</div>'),
                     (".c{width:90px;overflow-wrap:anywhere}", f'<div class="c">{LONG}</div>')),
    "text-spills-out-of-box": ((".b{width:90px;background:#eee;white-space:nowrap}", f'<div class="b"><span>{LONG}</span></div>'),
                               (".b{width:90px;background:#eee;overflow-wrap:anywhere}", f'<div class="b"><span>{LONG}</span></div>')),
    "text-off-screen": ((".o{position:absolute;left:-60px;top:20px}", '<div class="o">Total pipeline</div>'),
                        (".o{position:absolute;left:20px;top:20px}", '<div class="o">Total pipeline</div>')),
    "text-overlaps": ((".a,.b{position:absolute;left:30px;top:30px}", '<span class="a">$84,000</span><span class="b">Negotiation</span>'),
                      (".a{position:absolute;left:30px;top:30px}.b{position:absolute;left:30px;top:80px}",
                       '<span class="a">$84,000</span><span class="b">Negotiation</span>')),
    "text-too-small": ((".s{font-size:9px}", '<p class="s">Closes Jan 15</p>'), (".s{font-size:14px}", '<p class="s">Closes Jan 15</p>')),
    "low-contrast": ((".g{color:#bbbbbb}", '<p class="g">Owner</p>'), (".g{color:#444444}", '<p class="g">Owner</p>')),
    "broken-value-shown": (("", "<p>Total: $NaN</p><p>Owner: undefined</p>"), ("", "<p>Total: $5</p><p>Owner: Ana</p>")),
    "script-error": (("", "<p>ok</p><script>window.__DATA__.deals.nope.length</script>"), ("", "<p>ok</p><script>window.__DATA__.deals.length</script>")),
    "tap-target-too-small": (
        (".t{width:20px;height:20px;padding:0;border:0;box-sizing:border-box}", '<button class="t" aria-label="Open">+</button>'),
        (".t{width:24px;height:24px;padding:0;border:0;box-sizing:border-box}", '<button class="t" aria-label="Open">+</button>'),
    ),
    "missing-accessible-name": (
        (".c{width:30px;height:30px}", '<button class="c"></button>'),
        (".c{width:30px;height:30px}", '<button class="c" aria-label="Close"></button>'),
    ),
}


def test_ellipsis_with_full_text_in_title_is_not_a_problem(browser):
    """Found on a real model page: a truncated name that keeps its full text in a title was wrongly reported as spilling."""
    css = ".card{width:200px;background:#eee;padding:8px}.n{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}"
    assert rules(browser, css, f'<div class="card"><p class="n" title="{LONG}">{LONG}</p></div>', size=(375, 812)) == set()
    assert "text-cut-off" in rules(browser, css, f'<div class="card"><p class="n">{LONG}</p></div>', size=(375, 812))


@pytest.mark.parametrize("css", [
    ".sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}",
    ".sr-only{position:absolute;clip-path:inset(50%)}",
    ".sr-only{position:absolute;width:1px;height:1px;overflow:hidden}",
])
def test_sr_only_table_caption_is_not_text_cut_off(browser, css):
    body = '<table><caption class="sr-only">Sales pipeline summary</caption><tr><td>Pipeline</td></tr></table>'
    assert "text-cut-off" not in rules(browser, css, body)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def rules(browser, css, body, size=(1280, 800)):
    return {d["rule"] for d in audit_cell(browser, PAGE.format(css=css, body=body), {"deals": []}, size)["defects"]}


@pytest.mark.parametrize("rule", sorted(TWINS))
def test_planted_problem_is_caught_and_clean_twin_is_not(browser, rule):
    bad, good = TWINS[rule]
    size = (375, 812) if rule == "tap-target-too-small" else (1280, 800)
    assert rule in rules(browser, *bad, size=size)
    assert rules(browser, *good, size=size) == set()
    assert rules(browser, *good, size=(375, 812)) == set()


def test_tap_target_rule_exempts_inline_text_links(browser):
    body = '<p>Read the <span><a href="#">guide</a></span> for details.</p>'
    assert "tap-target-too-small" not in rules(browser, "", body, size=(375, 812))


def test_accessible_name_rule_accepts_supported_name_sources(browser):
    body = ('<button>Save</button><button aria-label="Close"></button>'
            '<button aria-labelledby="name"></button><span id="name">More</span>'
            '<button title="Help"></button><label for="field">Field</label><input id="field">'
            '<input placeholder="Search"><label><select><option>One</option></select></label>')
    assert "missing-accessible-name" not in rules(browser, "", body)


def test_v1_grade_filters_v2_only_rules_but_v2_grade_counts_them(browser, monkeypatch):
    def datasets(suite):
        return {"sample": {"deals": []}, "long_names": {"deals": []}}

    def expect(data, suite="v1"):
        return {"items": {}, "order": [], "min_rows": 0, "all_rows": True, "empty": False, "metrics": {}}

    monkeypatch.setitem(SCREENS, "tiny", {"datasets": datasets, "expect": expect})
    html = PAGE.format(css=".c{width:20px;height:20px}", body='<button class="c"></button>')
    v1 = grade_page(html, screen="tiny", browser=browser, suite="v1")
    v2 = grade_page(html, screen="tiny", browser=browser, suite="v2")
    new_rules = {"tap-target-too-small", "missing-accessible-name"}
    assert all(not (new_rules & set(cell["layout"])) for cell in v1["cells"])
    assert any("tap-target-too-small" in cell["layout"] for cell in v2["cells"] if cell["device"] == "phone")
    assert not {"suite_survival", "heldout_survival_v2"} & set(v1)
    assert {"suite_survival", "heldout_survival_v2"} <= set(v2)


def test_v2_survival_ignores_too_slow_only():
    cells = [
        {"dataset": "sample", "device": "desktop", "layout": {}, "truth": {}},
        {"dataset": "missing_fields", "device": "desktop", "layout": {"too-slow": 1}, "truth": {}},
    ]
    v1 = summarize(cells)
    v2 = summarize(cells, suite="v2")
    assert "suite_survival" not in v1
    assert v1["real_data_survival"] == 0.0
    assert v2["suite_survival"] == 1.0
    assert v2["heldout_survival_v2"] == 1.0


def test_reference_pages(browser):
    robust = grade_page(open("realdata/refs/pipeline_robust.html").read(), browser=browser)
    assert robust["demo_clean"] and robust["real_data_survival"] == 1.0 and robust["problems_remaining"] == 0
    fragile = grade_page(open("realdata/refs/pipeline_fragile.html").read(), browser=browser)
    assert fragile["demo_clean"], "the fragile page must look fine on the client's sample"
    assert fragile["real_data_survival"] < 0.2
    found = {p[0] for p in fragile["problem_device_pairs"]}
    assert {"markup-injected", "wrong-order", "wrong-summary-number", "no-empty-state", "text-cut-off",
            "page-scrolls-sideways", "script-error"} <= found


def test_truth_checks():
    data = SCREENS["pipeline"]["datasets"]()["hard_numbers"]
    exp = SCREENS["pipeline"]["expect"](data)
    good_items = [{"id": i, "text": " ".join(exp["items"][i]["text"]) + " " + (exp["items"][i]["amount"] or "\u2014")}
                  for i in exp["order"]]
    metrics = {"total_pipeline": "$13,345,758,850", "deal_count": "8", "largest_deal": exp["metrics"]["largest_deal"][1]}
    seen = {"items": good_items, "metrics": metrics, "empty": False, "pwned": False}
    assert truth_problems(seen, exp) == {}
    assert "wrong-order" in truth_problems(dict(seen, items=good_items[::-1]), exp)
    assert "missing-row" in truth_problems(dict(seen, items=good_items[:-1]), exp)
    assert "wrong-summary-number" in truth_problems(dict(seen, metrics=dict(metrics, total_pipeline="$13,345,758,85")), exp)
    cut = [dict(good_items[0], text=good_items[0]["text"].replace("$12,345,678,901", "$12,345…"))] + good_items[1:]
    assert "wrong-or-hidden-value" in truth_problems(dict(seen, items=cut), exp)
    assert "markup-injected" in truth_problems(dict(seen, pwned=True), exp)


def test_amount_matching_and_prediction_scoring():
    assert has_amount("Total $1,234", "$1,234") and not has_amount("$1,234,567", "$1,234") and not has_amount("$11,234", "$1,234")
    assert has_amount("(4,200)".replace("(", "($"), "-$4,200") and not has_amount("$4,200", "-$4,200")
    res = {"problem_device_pairs": [["text-cut-off", "phone"], ["wrong-order", "desktop"]]}
    s = score_predictions([{"problem": "text-cut-off", "device": "phone"}, {"problem": "low-contrast", "device": "phone"}], res)
    assert s["correct"] == 1 and s["precision"] == 0.5 and s["recall"] == 0.5


def item_text(browser, css, body, size):
    from realdata.grader import AUDIT_JS
    ctx = browser.new_context(viewport={"width": size[0], "height": size[1]})
    page = ctx.new_page()
    page.set_content(PAGE.format(css=css, body=body))
    items = page.evaluate(AUDIT_JS)["items"]
    ctx.close()
    return items[0]["text"]


def test_value_behind_inner_sideways_scroll_is_not_readable(browser):
    """Found in the checker audit: a money column hidden behind a table's inner scroll on phones was not reported."""
    row = '<div class="w"><table style="width:900px"><tr data-item-id="d1"><td class="n">{name}</td><td style="padding-left:600px">$84,000</td></tr></table></div>'
    body = row.format(name=LONG)
    narrow = item_text(browser, ".w{width:300px;overflow-x:auto}.n{max-width:80px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}", body, (375, 812))
    assert "$84,000" not in narrow and LONG in narrow, "a cut-off name still counts as shown; a scrolled-away amount does not"
    wide = item_text(browser, ".w{width:1000px;overflow-x:auto}", body, (1280, 800))
    assert "$84,000" in wide and LONG in wide
    plain = item_text(browser, "", '<ul><li data-item-id="d1">Acme <b>$84,000</b></li></ul>', (375, 812))
    assert plain == "Acme $84,000"


def test_page_without_viewport_meta_shrinks_on_phones(browser):
    """Top failure in WebCompat (Guo et al. 2026): AI pages that render at desktop width and shrink to fit on phones."""
    bare = PAGE.replace('<meta name="viewport" content="width=device-width, initial-scale=1">', '').format(css="", body="<p>Total pipeline</p>")
    ok = PAGE.format(css="", body="<p>Total pipeline</p>")
    rules_of = lambda html, size: {d["rule"] for d in audit_cell(browser, html, {"deals": []}, size)["defects"]}
    assert "page-shrunk-to-fit" in rules_of(bare, (375, 812))
    assert "page-shrunk-to-fit" not in rules_of(ok, (375, 812))
    assert "page-shrunk-to-fit" not in rules_of(bare, (1280, 800))


def _expected_view(data, suite="v1", order=None, metric_overrides=None):
    expected = SCREENS["pipeline"]["expect"](data, suite=suite)
    items = []
    for item_id in order or expected["order"]:
        item = expected["items"][item_id]
        text = " ".join(norm(part) for part in item["text"])
        text += " " + (item["amount"] if item["amount"] is not None else "—")
        items.append({"id": item_id, "text": text})
    metrics = {
        name: value[0] if kind == "text_any" else value
        for name, (kind, value) in expected["metrics"].items()
    }
    metrics.update(metric_overrides or {})
    return {
        "items": items,
        "metrics": metrics,
        "empty": expected["empty"],
        "pwned": False,
    }


def test_v2_data_expectations_for_ties_emoji_and_whitespace():
    datasets = SCREENS["pipeline"]["datasets"](suite="v2")

    tied_data = datasets["duplicates_ties"]
    tied = tied_data["deals"]
    tied_expected = SCREENS["pipeline"]["expect"](tied_data, suite="v2")
    assert set(tied_expected["order"]) == {f"D-{i:04d}" for i in range(6)}
    ordered_amounts = [tied_expected["amounts"][item_id] for item_id in tied_expected["order"]]
    assert ordered_amounts == sorted(ordered_amounts, reverse=True)
    assert len(tied_expected["items"]) == len(tied) == 6
    assert tied_expected["items"]["D-0000"]["text"][0] == tied_expected["items"]["D-0001"]["text"][0]
    assert tied_expected["items"]["D-0000"]["amount"] == tied_expected["items"]["D-0001"]["amount"]
    assert tied_expected["metrics"]["largest_deal"][0] == "text_any"
    assert set(tied_expected["metrics"]["largest_deal"][1]) == {"Twin Holdings", "Equal Ventures"}
    by_amount = {}
    for item_id, amount in tied_expected["amounts"].items():
        by_amount.setdefault(amount, []).append(item_id)
    reverse_id_order = [
        item_id
        for amount in sorted(by_amount, reverse=True)
        for item_id in sorted(by_amount[amount], reverse=True)
    ]
    clean_twin = _expected_view(
        tied_data,
        suite="v2",
        order=reverse_id_order,
        metric_overrides={"largest_deal": "Equal Ventures"},
    )
    assert truth_problems(clean_twin, tied_expected) == {}

    emoji_data = datasets["emoji_names"]
    emoji = emoji_data["deals"]
    emoji_names = [deal["company"] for deal in emoji]
    assert len(emoji) == 6
    assert any("\u200d" in name for name in emoji_names)
    assert any("\U0001f1ef\U0001f1f5" in name for name in emoji_names)
    assert all(not unicodedata.combining(char) for name in emoji_names for char in name)
    emoji_expected = SCREENS["pipeline"]["expect"](emoji_data, suite="v2")
    assert all(emoji_expected["items"][deal["id"]]["text"][0] == deal["company"] for deal in emoji)
    assert truth_problems(_expected_view(emoji_data, suite="v2"), emoji_expected) == {}

    messy_data = datasets["messy_whitespace"]
    messy = messy_data["deals"]
    names = [deal["company"] for deal in messy]
    assert any(name.startswith(" ") and name.endswith(" ") for name in names)
    assert any("\t" in name for name in names)
    assert any("\n" in name for name in names)
    messy_expected = SCREENS["pipeline"]["expect"](messy_data, suite="v2")
    assert all(norm(messy_expected["items"][deal["id"]]["text"][0]) == norm(deal["company"]) for deal in messy)
    assert truth_problems(_expected_view(messy_data, suite="v2"), messy_expected) == {}


def test_v2_unbroken_strings_and_huge_list_are_deterministic():
    first = SCREENS["pipeline"]["datasets"](suite="v2")
    second = SCREENS["pipeline"]["datasets"](suite="v2")
    unbroken = first["unbroken_strings"]["deals"]
    assert len(unbroken) == 8
    assert all(max(len(word) for word in deal["company"].split()) >= 25 for deal in unbroken)
    assert len(first["huge_list"]["deals"]) == 5000
    assert first["huge_list"] == second["huge_list"]
    assert all(1000 <= deal["amount"] <= 2_000_000 for deal in first["huge_list"]["deals"])


def test_zoom_200_uses_640_css_pixels_at_dpr_2(browser):
    viewport = SUITES["v2"]["viewports"]["zoom_200"]
    data = SCREENS["pipeline"]["datasets"]()["sample"]
    seen = audit_cell(
        browser,
        PAGE.format(css="", body="<p>Zoom test</p>"),
        data,
        viewport,
        **RENDER_OPTIONS["zoom_200"],
    )
    assert seen["devicePixelRatio"] == 2
    assert seen["innerWidth"] == 640


def test_v1_robust_grade_matches_saved_result(browser):
    root = Path(__file__).resolve().parents[1]
    baseline = json.loads((root / "results/design/pipeline_robust/round_0.json").read_text())
    actual = grade_page((root / "realdata/refs/pipeline_robust.html").read_text(), browser=browser, suite="v1")

    def without_timing(result):
        stable = {key: value for key, value in result.items()}
        stable["cells"] = [{key: value for key, value in cell.items() if key != "ms"} for cell in result["cells"]]
        return stable

    assert without_timing(actual) == without_timing(baseline)


def test_v2_reference_survival(browser):
    root = Path(__file__).resolve().parents[1]
    robust = grade_page((root / "realdata/refs/pipeline_robust.html").read_text(), browser=browser, suite="v2")
    fragile = grade_page((root / "realdata/refs/pipeline_fragile.html").read_text(), browser=browser, suite="v2")
    assert robust["suite_survival"] == 1.0
    assert fragile["suite_survival"] < 0.5
    assert fragile["heldout_survival_v2"] < 0.5
    assert V2_NEW_HELDOUT <= {cell["dataset"] for cell in robust["cells"]}
    assert set(SUITES["v2"]["viewports"]) == {cell["device"] for cell in robust["cells"]}


def test_name_length_stress_yield_on_reference_pages(browser):
    root = Path(__file__).resolve().parents[1]
    fragile = (root / "realdata" / "refs" / "pipeline_fragile.html").read_text()
    robust = (root / "realdata" / "refs" / "pipeline_robust.html").read_text()

    fragile_curve = measure_axis(browser, fragile, "name_length", "phone")
    robust_curve = measure_axis(browser, robust, "name_length", "phone")

    first_fragile_break = next(
        level for level, breaks in zip(fragile_curve["levels"], fragile_curve["breaks"]) if breaks
    )
    assert first_fragile_break <= 100
    assert robust_curve["yield"] is not None
    assert robust_curve["yield"] >= fragile_curve["yield"]
