"""Loads a page in headless Chromium with each data set at each screen size and measures it.
No model is involved in grading."""
import json
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from .screens import HELDOUT_V2, RENDER_OPTIONS, SCREENS, SUITES, has_amount, norm

AUDIT_JS = (Path(__file__).parent / "audit.js").read_text()
LAYOUT_RULES = ["page-scrolls-sideways", "text-cut-off", "text-spills-out-of-box", "text-off-screen", "text-overlaps",
                "text-too-small", "low-contrast", "broken-value-shown", "script-error", "too-slow", "page-shrunk-to-fit",
                "tap-target-too-small", "missing-accessible-name"]
V2_ONLY_RULES = {"tap-target-too-small", "missing-accessible-name"}
TRUTH_RULES = ["missing-row", "wrong-or-hidden-value", "wrong-order", "wrong-summary-number", "no-empty-state",
               "markup-injected"]
PROBLEMS = LAYOUT_RULES + TRUTH_RULES
SLOW_MS = 4000


def truth_problems(seen, exp):
    """Compare what is readable on screen with what the data says."""
    out = {}
    by_id = {}
    for it in seen["items"]:
        by_id.setdefault(it["id"], it)
    ids = [i for i in dict.fromkeys(it["id"] for it in seen["items"]) if i in exp["items"]]
    if exp.get("tie_agnostic"):
        visible = set(ids)
        if exp["all_rows"]:
            missing = [i for i in exp["items"] if i not in visible]
            if missing:
                out["missing-row"] = len(missing)
        else:
            amounts = exp["amounts"]
            threshold = amounts[exp["order"][exp["min_rows"] - 1]]
            if threshold is None:
                mandatory = {i for i, amount in amounts.items() if amount is not None}
                cutoff = {i for i, amount in amounts.items() if amount is None}
            else:
                mandatory = {i for i, amount in amounts.items() if amount is not None and amount > threshold}
                cutoff = {i for i, amount in amounts.items() if amount == threshold}
            required_at_cutoff = max(0, exp["min_rows"] - len(mandatory))
            absent = len(mandatory - visible)
            short = max(0, required_at_cutoff - len(cutoff & visible))
            if len(ids) < exp["min_rows"] or absent or short:
                out["missing-row"] = max(exp["min_rows"] - len(ids), 0) + absent + short or 1
    else:
        need = list(exp["items"]) if exp["all_rows"] else exp["order"][:exp["min_rows"]]
        missing = [i for i in need if i not in by_id]
        if missing or (not exp["all_rows"] and len(ids) < exp["min_rows"]):
            out["missing-row"] = len(missing) or 1
    bad = 0
    for i in ids:
        text, e = by_id[i]["text"], exp["items"][i]
        ok = all(norm(t) in text for t in e["text"])
        ok = ok and (has_amount(text, e["amount"]) if e["amount"] is not None else ("\u2014" in text))
        bad += not ok
    if bad:
        out["wrong-or-hidden-value"] = bad
    if exp.get("tie_agnostic"):
        order_keys = [(exp["amounts"][i] is None, -(exp["amounts"][i] or 0)) for i in ids]
        if order_keys != sorted(order_keys):
            out["wrong-order"] = 1
    elif ids != [i for i in exp["order"] if i in set(ids)] or ids != exp["order"][:len(ids)]:
        out["wrong-order"] = 1
    wrong = 0
    for name, (kind, want) in exp["metrics"].items():
        got = seen["metrics"].get(name)
        if got is None:
            wrong += 1
        elif kind == "amount":
            wrong += not has_amount(got, want)
        elif kind == "count":
            wrong += not any(has_amount(got, w) for w in (want, "{:,}".format(int(want))))
        elif kind == "text_any":
            wrong += not any(norm(candidate) in norm(got) for candidate in want)
        else:
            wrong += norm(want) not in norm(got)
    if wrong:
        out["wrong-summary-number"] = wrong
    if exp["empty"] and not seen["empty"]:
        out["no-empty-state"] = 1
    if seen["pwned"]:
        out["markup-injected"] = 1
    return out


def inject(html, data):
    """Put the data where the client's app would: on window before any page script runs."""
    tag = "<script>window.__DATA__ = " + json.dumps(data).replace("</", "<\\/") + ";</script>"
    for pat in (r"<head[^>]*>", r"<html[^>]*>", r"<!doctype[^>]*>"):
        m = re.search(pat, html, re.I)
        if m:
            return html[:m.end()] + tag + html[m.end():]
    return tag + html


def audit_cell(browser, html, data, size, *, device_scale_factor=1, is_mobile=None, post_load_css=None, screen="pipeline"):
    if screen != "pipeline":
        from .visual import visual_problems
    # phones and tablets honour <meta name="viewport"> like real devices; a page without one renders 980px wide and shrinks
    mobile = size[0] < 1024 if is_mobile is None else is_mobile
    ctx = browser.new_context(viewport={"width": size[0], "height": size[1]},
                              device_scale_factor=device_scale_factor, is_mobile=mobile, has_touch=mobile)
    ctx.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)[:120]))
    if screen != "pipeline":
        page.on("console", lambda msg: errors.append(msg.text[:120]) if msg.type == "error" else None)
    html = inject(html, data)
    t0 = time.time()
    try:
        page.set_content(html, wait_until="load", timeout=15000)
        page.wait_for_timeout(250)
        if post_load_css:
            page.add_style_tag(content=post_load_css)
        ms = (time.time() - t0) * 1000 - 250
        seen = page.evaluate(AUDIT_JS)
        if screen != "pipeline":
            layout, truth = visual_problems(page, screen, data, size, SLOW_MS)
            seen["truth"] = truth
            seen["defects"].extend({"rule": rule, "detail": "", "el": ""} for rule in layout)
            if seen["pwned"]:
                truth["markup-injected"] = 1
    except Exception as e:  # page hung or crashed
        ctx.close()
        return {"defects": [{"rule": "script-error", "detail": str(e)[:120], "el": ""}], "items": [], "metrics": {},
                "empty": False, "pwned": False, "ms": 15000}
    ctx.close()
    seen["ms"] = round(ms)
    for e in errors[:3]:
        seen["defects"].append({"rule": "script-error", "detail": e, "el": ""})
    if ms > SLOW_MS:
        seen["defects"].append({"rule": "too-slow", "detail": f"{ms:.0f} ms to render", "el": ""})
    return seen


def grade_page(html, screen="pipeline", browser=None, suite="v1"):
    if suite not in SUITES:
        raise ValueError(f"unknown suite: {suite}")
    sc = SCREENS[screen]
    suite_config = SUITES[suite]
    own = None
    if browser is None:
        own = sync_playwright().start()
        browser = own.chromium.launch()
    cells = []
    try:
        for dname, data in sc["datasets"](suite=suite).items():
            exp = sc["expect"](data, suite=suite) if "expect" in sc else None
            for vname, size in suite_config["viewports"].items():
                seen = audit_cell(browser, html, data, size, screen=screen if exp is None else "pipeline",
                                  **RENDER_OPTIONS.get(vname, {}))
                layout = {}
                defects = _summary_defects(seen["defects"], suite)
                for d in defects:
                    layout[d["rule"]] = layout.get(d["rule"], 0) + 1
                truth = truth_problems(seen, exp) if exp is not None else seen.get("truth", {})
                cells.append({"dataset": dname, "device": vname, "layout": layout, "truth": truth,
                              "examples": defects[:4], "ms": seen["ms"]})
    finally:
        if own:
            browser.close()
            own.stop()
    return summarize(cells, suite=suite)


def _summary_defects(defects, suite):
    return [d for d in defects if suite == "v2" or d["rule"] not in V2_ONLY_RULES]


def summarize(cells, suite="v1"):
    real = [c for c in cells if c["dataset"] != "sample"]
    demo = [c for c in cells if c["dataset"] == "sample" and c["device"] == "desktop"][0]
    clean = lambda c: not c["layout"] and not c["truth"]
    pairs = sorted({(r, c["device"]) for c in real for r in list(c["layout"]) + list(c["truth"])})
    # problems the real data caused: not already present on the tidy sample at the same screen size
    on_sample = {c["device"]: set(c["layout"]) | set(c["truth"]) for c in cells if c["dataset"] == "sample"}
    caused = [(set(c["layout"]) | set(c["truth"])) - on_sample.get(c["device"], set()) for c in real]
    result = {
        "demo_clean": clean(demo),
        "problems_on_sample": sum(len(v) for v in on_sample.values()),
        "survives_real_data": round(sum(not x for x in caused) / len(real), 3),
        "problems_caused_by_real_data": sum(len(x) for x in caused),
        "real_data_survival": round(sum(clean(c) for c in real) / len(real), 3),
        "layout_survival": round(sum(not c["layout"] for c in real) / len(real), 3),
        "truth_survival": round(sum(not c["truth"] for c in real) / len(real), 3),
        "problems_remaining": sum(len(c["layout"]) + len(c["truth"]) for c in real),
        "problem_device_pairs": [list(p) for p in pairs],
        "cells": cells,
    }
    if suite == "v2":
        clean_v2 = lambda c: not any(rule != "too-slow" for rule in c["layout"]) and not c["truth"]
        heldout = [c for c in real if c["dataset"] in HELDOUT_V2]
        result["heldout_survival_v2"] = round(sum(clean_v2(c) for c in heldout) / len(heldout), 3) if heldout else None
        result["suite_survival"] = round(sum(clean_v2(c) for c in real) / len(real), 3)
    return result


def score_predictions(predicted, result):
    """predicted: [{"problem": <one of PROBLEMS>, "device": desktop|tablet|phone}]"""
    truth = {tuple(p) for p in result["problem_device_pairs"]}
    pred = {(str(p.get("problem")), str(p.get("device"))) for p in predicted if isinstance(p, dict)}
    hit = len(pred & truth)
    prec = hit / len(pred) if pred else 0.0
    rec = hit / len(truth) if truth else 1.0
    return {"predicted": len(pred), "actual": len(truth), "correct": hit, "precision": round(prec, 3),
            "recall": round(rec, 3), "f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0}
