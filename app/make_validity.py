#!/usr/bin/env python3
"""Build app/validity.html, the "Does it work?" page: evidence the grader can be trusted, from repo artifacts only.

  .venv/bin/python app/make_validity.py            # run the checks and regrades, save app/validity.json, render
  .venv/bin/python app/make_validity.py --render   # re-render app/validity.html from app/validity.json

Regrades run one at a time in one browser: the too-slow rule times the page, so parallel load changes it.
"""
import argparse
import datetime
import html
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
APP = ROOT / "app"
DESIGNS = ROOT / "results" / "design"
AUDIT = ROOT / "results" / "checker_audit"
RETEST = [("pipeline_openai_gpt-5.2__tickets__run1", 2), ("pipeline_meta_muse-spark-open__self__run2", 1),
          ("pipeline_amazon_ergo-1.0__blind__run1", 0)]
SIZES = {"desktop": (1280, 800), "phone": (375, 812)}


def load_twin_tests():
    spec = importlib.util.spec_from_file_location("twin_tests", ROOT / "tests" / "test_realdata.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_pytest():
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "r.xml"
        subprocess.run([sys.executable, "-m", "pytest", "tests/test_realdata.py", "-q", f"--junitxml={xml}"],
                       cwd=ROOT, capture_output=True)
        tests = []
        for case in ET.parse(xml).getroot().iter("testcase"):
            failed = any(c.tag in ("failure", "error") for c in case)
            skipped = any(c.tag == "skipped" for c in case)
            tests.append({"name": case.get("name"), "outcome": "failed" if failed else "skipped" if skipped else "passed"})
    return tests


def planted(browser, mod):
    from realdata.grader import LAYOUT_RULES, TRUTH_RULES, audit_cell

    def rules(css, body, size):
        return sorted({d["rule"] for d in audit_cell(browser, mod.PAGE.format(css=css, body=body), {"deals": []}, size)["defects"]})

    rows = []
    for rule in sorted(mod.TWINS):
        bad, good = mod.TWINS[rule]
        broken = rules(*bad, SIZES["desktop"])
        rows.append({"rule": rule, "broken_page_flags": broken, "clean_desktop_flags": rules(*good, SIZES["desktop"]),
                     "clean_phone_flags": rules(*good, SIZES["phone"])})
    return {"rows": rows, "layout_rules": LAYOUT_RULES, "truth_rules": TRUTH_RULES, "pytest": run_pytest()}


def real_cells(result):
    return [{"dataset": c["dataset"], "device": c["device"], "problems": sorted(set(c["layout"]) | set(c["truth"]))}
            for c in result["cells"] if c["dataset"] != "sample"]


def references():
    out = {}
    for name in ("pipeline_robust", "pipeline_fragile"):
        r = json.loads((DESIGNS / name / "round_0.json").read_text())
        out[name] = {"survival": r["real_data_survival"], "demo_clean": r["demo_clean"], "cells": real_cells(r)}
    models = []
    for d in sorted(DESIGNS.iterdir()):
        s = d / "summary.json"
        if d.name in out or not s.exists():
            continue
        last = json.loads(s.read_text())["rounds"][-1]
        models.append({"id": d.name, "survival": last["real_data_survival"]})
    return {"refs": out, "models": models}


def audit():
    labels = json.loads((AUDIT / "labels.json").read_text())
    text = (AUDIT / "AUDIT.md").read_text()
    table = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 4 and cells[0] != "View" and not set(cells[0]) <= set("-"):
            table.append({"views": cells[0], "checker": cells[1], "human": cells[2], "verdict": cells[3]})
    rows = []
    for x in labels:
        checker, human = bool(x["flagged_layout"]), bool(x["human_visible_problem"])
        verdict = next((t["verdict"] for t in table if "part" not in t["views"]
                        and str(x["id"]) in re.findall(r"\d+", t["views"])), "")
        rows.append({"id": x["id"], "dataset": x["dataset"], "device": x["device"], "checker": checker, "human": human,
                     "rules": x["flagged_layout"], "note": x["human_note"], "verdict": verdict})
    return {"rows": rows, "adjudication": table, "intro": text.split("\n\n")[1].replace("\n", " ")}


def comparable(cell):
    layout = {k: v for k, v in cell["layout"].items() if k != "too-slow"}
    return {"layout": layout, "truth": cell["truth"]}


def retest(browser):
    from realdata.grader import grade_page
    out = []
    for design, rnd in RETEST:
        page = (DESIGNS / design / f"round_{rnd}.html").read_text()
        saved = json.loads((DESIGNS / design / f"round_{rnd}.json").read_text())
        runs = [grade_page(page, "pipeline", browser) for _ in range(2)]
        cells = []
        for a, b, s in zip(runs[0]["cells"], runs[1]["cells"], saved["cells"]):
            assert (a["dataset"], a["device"]) == (b["dataset"], b["device"]) == (s["dataset"], s["device"])
            cells.append({"dataset": a["dataset"], "device": a["device"], "same": comparable(a) == comparable(b),
                          "same_as_saved": comparable(a) == comparable(s),
                          "slow": ["too-slow" in a["layout"], "too-slow" in b["layout"]], "ms": [a["ms"], b["ms"]],
                          "problems": sorted((set(a["layout"]) | set(a["truth"])) - {"too-slow"})})
        out.append({"design": design, "round": rnd, "survival": [r["real_data_survival"] for r in runs],
                    "saved_survival": saved["real_data_survival"], "cells": cells})
    return out


def collect():
    from playwright.sync_api import sync_playwright
    mod = load_twin_tests()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            data = {"planted": planted(browser, mod), "retest": retest(browser)}
        finally:
            browser.close()
    data["references"] = references()
    data["audit"] = audit()
    data["generated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    data["commit"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                                    text=True).stdout.strip()
    return data


# ---------- rendering ----------

e = html.escape
OK, BAD, MUTE = "#1f7a4d", "#c2412d", "#8a8a85"
CSS = """
:root{--ink:#1b1b19;--mute:#6b6b66;--line:#e4e2dc;--bg:#f6f5f1;--card:#fff;--ok:#1f7a4d;--bad:#c2412d;--okbg:#e6f2ea;--badbg:#f8e5e0}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
header{padding:14px 20px;border-bottom:1px solid var(--line);background:var(--card);display:flex;gap:16px;align-items:baseline;flex-wrap:wrap}
header h1{font-size:20px;margin:0}header p{margin:0;color:var(--mute)}header a{margin-left:auto;color:var(--ink);font-size:14px;border:1px solid var(--line);border-radius:8px;padding:6px 12px;text-decoration:none}
main{max-width:1080px;margin:0 auto;padding:24px 20px 60px}
.lead{font-size:17px;max-width:760px;margin:0 0 20px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:28px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.kpi b{display:block;font-size:26px;letter-spacing:-.02em}.kpi span{color:var(--mute);font-size:13px}
section.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 22px;margin-bottom:18px}
section.card h2{margin:0 0 4px;font-size:18px}.num{display:inline-block;width:24px;height:24px;border-radius:50%;background:var(--ink);color:#fff;font-size:13px;text-align:center;line-height:24px;margin-right:8px}
.q{color:var(--mute);margin:0 0 14px}.ans{background:var(--bg);border-radius:10px;padding:10px 14px;margin:0 0 16px}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-size:12px;color:var(--mute);font-weight:600}
.pill{display:inline-block;padding:1px 8px;border-radius:99px;font-size:12px;font-weight:600}
.pill.ok{background:var(--okbg);color:var(--ok)}.pill.bad{background:var(--badbg);color:var(--bad)}.pill.mute{background:var(--bg);color:var(--mute)}
code{font:12px ui-monospace,Menlo,monospace;background:var(--bg);padding:1px 5px;border-radius:4px}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px}
.note{font-size:13px;color:var(--mute)}.small{font-size:12px}
.legend{display:flex;gap:14px;font-size:12px;color:var(--mute);margin:8px 0}.legend i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;vertical-align:-1px}
ul.limits li{margin-bottom:8px}footer{color:var(--mute);font-size:12px;text-align:center}
"""


def pill(ok, yes="yes", no="no"):
    return f'<span class="pill {"ok" if ok else "bad"}">{e(yes if ok else no)}</span>'


def md(s):
    s = e(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", s)


def grid_svg(cells, color, title, cw=56, ch=24):
    datasets = list(dict.fromkeys(c["dataset"] for c in cells))
    devices = list(dict.fromkeys(c["device"] for c in cells))
    left, top = 104, 18
    w, h = left + cw * len(devices) + 4, top + ch * len(datasets) + 4
    out = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{e(title)}">']
    for j, dev in enumerate(devices):
        out.append(f'<text x="{left + j * cw + cw / 2 - 2}" y="12" font-size="{10 if cw > 40 else 9}" fill="{MUTE}" text-anchor="middle">{e(dev)}</text>')
    for i, ds in enumerate(datasets):
        out.append(f'<text x="{left - 8}" y="{top + i * ch + ch / 2 + 2}" font-size="{11 if ch > 18 else 10}" fill="#444" text-anchor="end">{e(ds.replace("_", " "))}</text>')
        for j, dev in enumerate(devices):
            c = next(x for x in cells if x["dataset"] == ds and x["device"] == dev)
            fill, tip = color(c)
            out.append(f'<rect x="{left + j * cw}" y="{top + i * ch}" width="{cw - 4}" height="{ch - 4}" rx="4" fill="{fill}">'
                       f'<title>{e(ds)} / {e(dev)}: {e(tip)}</title></rect>')
    out.append("</svg>")
    return "".join(out)


def strip_svg(models, refs):
    w, h, pad = 640, 84, 30
    x = lambda v: pad + v * (w - 2 * pad)
    out = [f'<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px" role="img" aria-label="Survival of every saved design">',
           f'<line x1="{pad}" x2="{w - pad}" y1="40" y2="40" stroke="#ddd"/>']
    for t in (0, .25, .5, .75, 1):
        out.append(f'<text x="{x(t)}" y="78" font-size="10" fill="{MUTE}" text-anchor="middle">{round(t * 24)}/24</text>')
    seen = {}
    for m in models:
        k = round(m["survival"], 3)
        seen[k] = seen.get(k, 0) + 1
        out.append(f'<circle cx="{x(m["survival"])}" cy="{40 - (seen[k] - 1) * 7}" r="4.5" fill="#8f8c84" fill-opacity=".7">'
                   f'<title>{e(m["id"])}: {m["survival"]:.0%}</title></circle>')
    for name, lab, col in (("pipeline_fragile", "fragile ref", BAD), ("pipeline_robust", "robust ref", OK)):
        v = refs[name]["survival"]
        out.append(f'<path d="M{x(v)} 48 l-6 10 h12z" fill="{col}"/><text x="{x(v)}" y="68" font-size="11" fill="{col}" '
                   f'text-anchor="{"start" if v < .5 else "end"}" font-weight="600">{lab}</text>')
    out.append("</svg>")
    return "".join(out)


def bar_svg(parts, w=420):
    total = sum(n for _, n, _ in parts)
    out, x = [f'<svg viewBox="0 0 {w} 30" width="100%" style="max-width:{w}px" role="img" aria-label="Agreement breakdown">'], 0
    for label, n, col in parts:
        bw = w * n / total
        out.append(f'<rect x="{x}" y="0" width="{max(bw - 2, 0)}" height="30" rx="4" fill="{col}"><title>{e(label)}: {n}</title></rect>')
        if bw > 22:
            out.append(f'<text x="{x + bw / 2 - 1}" y="19" font-size="12" fill="#fff" text-anchor="middle" font-weight="600">{n}</text>')
        x += bw
    out.append("</svg>")
    return "".join(out)


def render(d):
    P, R, A, T = d["planted"], d["references"], d["audit"], d["retest"]
    caught = sum(r["rule"] in r["broken_page_flags"] for r in P["rows"])
    quiet = sum(not r["clean_desktop_flags"] and not r["clean_phone_flags"] for r in P["rows"])
    alarms = sum(bool(r["clean_desktop_flags"]) + bool(r["clean_phone_flags"]) for r in P["rows"])
    n_rules = len(P["rows"])
    tests_ok = sum(t["outcome"] == "passed" for t in P["pytest"])
    rob, fra = R["refs"]["pipeline_robust"], R["refs"]["pipeline_fragile"]
    rob_n, fra_n = sum(not c["problems"] for c in rob["cells"]), sum(not c["problems"] for c in fra["cells"])
    rows = A["rows"]
    both = sum(r["checker"] and r["human"] for r in rows)
    neither = sum(not r["checker"] and not r["human"] for r in rows)
    conly = [r for r in rows if r["checker"] and not r["human"]]
    honly = [r for r in rows if r["human"] and not r["checker"]]
    agree = both + neither
    conly_right = sum(r["verdict"].lower().startswith("checker right") for r in conly)
    all_cells = [c for t in T for c in t["cells"]]
    same = sum(c["same"] for c in all_cells)
    slow_cells = sum(any(c["slow"]) for c in all_cells)
    saved_same = sum(c["same_as_saved"] for c in all_cells)
    max_ms = max(max(c["ms"]) for c in all_cells)

    h = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>Margin: does it work?</title><style>{CSS}</style></head><body>'
         '<header><h1>Margin</h1><p>Does the grader actually work? Evidence from the repo, not claims.</p>'
         '<a href="./">&larr; Back to viewer</a></header><main>'
         '<p class="lead">Margin grades a page by rendering it in a real browser on 8 kinds of real client data at 3 screen sizes '
         'and checking 16 rules. A score is only worth something if the checker is right. These five checks test that.</p>',
         '<div class="kpis">',
         f'<div class="kpi"><b>{caught}/{n_rules}</b><span>planted problems caught; {quiet}/{n_rules} clean twins left alone</span></div>',
         f'<div class="kpi"><b>{rob_n} vs {fra_n}</b><span>of 24 real-data views clean: robust vs fragile reference page</span></div>',
         f'<div class="kpi"><b>{agree}/{len(rows)}</b><span>views where the checker agreed with a blind human label</span></div>',
         f'<div class="kpi"><b>{same}/{len(all_cells)}</b><span>cells identical when the same page is graded twice</span></div>',
         '</div>']

    # 1 planted
    h.append('<section class="card"><h2><span class="num">1</span>Does it catch a problem it should catch?</h2>'
             '<p class="q">For each layout rule, a tiny page has exactly that one problem planted. Its twin is the same page with the problem fixed. '
             'A good checker flags the broken page and stays silent on the twin, on desktop and on phone.</p>'
             f'<p class="ans">Caught on the broken page: <b>{caught} of {n_rules}</b>. Any alarm on a clean twin: <b>{alarms} of {2 * n_rules}</b> checks. '
             f'<code>tests/test_realdata.py</code>: <b>{tests_ok} of {len(P["pytest"])}</b> tests pass.</p>'
             '<table><thead><tr><th>Rule</th><th>Broken page caught</th><th>Clean twin, desktop</th><th>Clean twin, phone</th><th>Everything flagged on the broken page</th></tr></thead><tbody>')
    for r in P["rows"]:
        quiet_d, quiet_p = not r["clean_desktop_flags"], not r["clean_phone_flags"]
        h.append(f'<tr><td><code>{e(r["rule"])}</code></td><td>{pill(r["rule"] in r["broken_page_flags"], "caught", "missed")}</td>'
                 f'<td>{pill(quiet_d, "silent", "false alarm: " + ", ".join(r["clean_desktop_flags"]))}</td>'
                 f'<td>{pill(quiet_p, "silent", "false alarm: " + ", ".join(r["clean_phone_flags"]))}</td>'
                 f'<td class="small">{e(", ".join(r["broken_page_flags"]) or "nothing")}</td></tr>')
    untwinned = [x for x in P["layout_rules"] if x not in {r["rule"] for r in P["rows"]}]
    h.append('</tbody></table>')
    h.append('<details style="margin-top:12px"><summary class="note">All tests in tests/test_realdata.py</summary><table><tbody>')
    for t in P["pytest"]:
        h.append(f'<tr><td class="small"><code>{e(t["name"])}</code></td><td>{pill(t["outcome"] == "passed", "passed", t["outcome"])}</td></tr>')
    h.append(f'</tbody></table></details><p class="note">The {len(P["truth_rules"])} data-truth rules (wrong order, missing row, wrong total, ...) are checked '
             f'in <code>test_truth_checks</code> instead. No planted twin for: {e(", ".join(untwinned))}.</p></section>')

    # 2 references
    def ref_color(c):
        return (OK if not c["problems"] else BAD), ("clean" if not c["problems"] else ", ".join(c["problems"]))
    h.append('<section class="card"><h2><span class="num">2</span>Does it tell a solid page from a fragile one?</h2>'
             '<p class="q">Two hand-made reference pages look the same on the tidy sample data. One was built to handle real data; the other '
             'was built the way rushed pages often are. A useful score must pull them far apart.</p>'
             f'<p class="ans">Robust page: <b>{rob_n}/24</b> real-data views clean. Fragile page: <b>{fra_n}/24</b>. '
             f'Both look clean on the sample at desktop size: {pill(rob["demo_clean"] and fra["demo_clean"])}.</p><div class="two">'
             f'<div><b style="display:block;margin-bottom:4px">Robust reference</b>{grid_svg(rob["cells"], ref_color, "robust reference grid")}</div>'
             f'<div><b style="display:block;margin-bottom:4px">Fragile reference</b>{grid_svg(fra["cells"], ref_color, "fragile reference grid")}</div></div>'
             f'<div class="legend"><span><i style="background:{OK}"></i>no problem</span><span><i style="background:{BAD}"></i>problem (hover for which)</span></div>'
             f'<p style="margin:16px 0 4px"><b>Where the {len(R["models"])} saved model designs land</b> (final round, grey dots)</p>'
             f'{strip_svg(R["models"], R["refs"])}'
             '<p class="note">Model designs spread across the whole range between the two references, so the score is not stuck at either end.</p></section>')

    # 3 audit
    h.append('<section class="card"><h2><span class="num">3</span>Does it agree with a person looking at the page?</h2>'
             f'<p class="q">{e(A["intro"])}</p>'
             f'<p class="ans">Raw agreement: <b>{agree} of {len(rows)}</b> views. Checker-only flags: <b>{len(conly)}</b>; on review, the checker was right in '
             f'<b>{conly_right}</b> of them. Human-only (checker missed it): <b>{len(honly)}</b>.</p>'
             + bar_svg([("both flag", both, OK), ("both pass", neither, "#5fa77f"), ("checker only", len(conly), "#d39b2a"), ("human only", len(honly), BAD)]) +
             f'<div class="legend"><span><i style="background:{OK}"></i>both flag ({both})</span><span><i style="background:#5fa77f"></i>both pass ({neither})</span>'
             f'<span><i style="background:#d39b2a"></i>checker only ({len(conly)})</span><span><i style="background:{BAD}"></i>human only ({len(honly)})</span></div>'
             '<table style="margin-top:10px"><thead><tr><th>View</th><th>Checker said</th><th>Human said</th><th>Who was right</th></tr></thead><tbody>')
    for t in A["adjudication"]:
        h.append(f'<tr><td>{md(t["views"])}</td><td class="small">{md(t["checker"])}</td><td class="small">{md(t["human"])}</td><td class="small">{md(t["verdict"])}</td></tr>')
    h.append('</tbody></table><details style="margin-top:12px"><summary class="note">All 24 labelled views</summary><table><thead><tr><th>#</th><th>Data</th><th>Screen</th>'
             '<th>Checker</th><th>Human</th><th>Human note</th></tr></thead><tbody>')
    for r in rows:
        h.append(f'<tr><td>{r["id"]}</td><td>{e(r["dataset"])}</td><td>{e(r["device"])}</td>'
                 f'<td class="small">{e(", ".join(r["rules"])) or "pass"}</td><td>{"problem" if r["human"] else "fine"}</td><td class="small">{e(r["note"])}</td></tr>')
    h.append('</tbody></table></details></section>')

    # 4 retest
    h.append('<section class="card"><h2><span class="num">4</span>Same page, same score?</h2>'
             f'<p class="q">{len(T)} saved model designs, each graded twice in a row with the repo\'s grader (one browser, nothing else running). '
             'Each square is one data set &times; screen size; it is green if both runs found exactly the same problems. '
             'The <code>too-slow</code> rule times the render, so it depends on machine load; it is reported on its own.</p>'
             f'<p class="ans">Identical: <b>{same} of {len(all_cells)}</b> cells (too-slow excluded). '
             f'Cells where either run tripped too-slow: <b>{slow_cells}</b> (slowest render {max_ms} ms; limit 4000 ms). '
             f'Matches the grade saved in the repo: <b>{saved_same} of {len(all_cells)}</b>.</p>'
             '<table><thead><tr><th>Design</th><th>Run 1 vs run 2</th><th>Survival run 1 / run 2 / saved</th><th>too-slow</th></tr></thead><tbody>')
    for t in T:
        def col(c):
            return (OK if c["same"] else BAD), ("same" if c["same"] else "different") + "; " + (", ".join(c["problems"]) or "clean") + f'; {c["ms"][0]}/{c["ms"][1]} ms'
        n_same = sum(c["same"] for c in t["cells"])
        slow = sum(any(c["slow"]) for c in t["cells"])
        label = t["design"].replace("pipeline_", "").replace("__", " · ")
        h.append(f'<tr><td class="small"><b>{e(label)}</b><br>round {t["round"]}<br>{n_same}/{len(t["cells"])} identical</td>'
                 f'<td>{grid_svg(t["cells"], col, "retest grid " + label, cw=40, ch=16)}</td>'
                 f'<td>{" / ".join(f"{s:.0%}" for s in t["survival"] + [t["saved_survival"]])}</td>'
                 f'<td>{pill(slow == 0, "0 cells", f"{slow} cells")}</td></tr>')
    h.append('</tbody></table></section>')

    # 5 limits
    miss = honly[0] if honly else None
    h.append('<section class="card"><h2><span class="num">5</span>What this does not show</h2><ul class="limits">'
             f'<li><b>Small human check.</b> {len(rows)} views, one labeller. It is a spot check, not a measured accuracy rate.</li>'
             + (f'<li><b>Known blind spot.</b> View {miss["id"]}: {e(miss["note"])}. A table that scrolls inside its own box hides columns '
                'without making the page scroll or clipping text, so no rule fires.</li>' if miss else '') +
             '<li><b>Rules, not taste.</b> Contrast and font-size use fixed thresholds (WCAG AA 4.5:1, 11px). A 4.4:1 grey counts as a '
             'problem even when nobody would notice; a page can pass every rule and still look bad.</li>'
             '<li><b>Timing is load-sensitive.</b> <code>too-slow</code> measures wall-clock render time. Grading many pages in parallel '
             'trips it falsely, so grades must run one at a time.</li>'
             f'<li><b>Planted problems are simple.</b> Each twin has one obvious defect. Real pages mix several; {", ".join(untwinned) or "every rule"} has no planted twin.</li>'
             f'<li><b>Only {len(T)} pages retested</b>, twice each, on one machine. Different fonts or browser versions could change results '
             '(missing CJK fonts once turned names into boxes).</li>'
             '<li><b>One screen type.</b> Everything here is the sales-pipeline screen.</li></ul></section>')

    h.append(f'<footer>Generated {e(d["generated"])} from commit {e(d["commit"])} by <code>app/make_validity.py</code>. '
             'Raw numbers: <a href="validity.json">validity.json</a>.</footer></main></body></html>')
    return "".join(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true", help="re-render from app/validity.json without re-running checks")
    args = ap.parse_args()
    path = APP / "validity.json"
    if args.render:
        data = json.loads(path.read_text())
    else:
        data = collect()
        path.write_text(json.dumps(data, indent=1))
    (APP / "validity.html").write_text(render(data))
    print(f"Wrote {APP / 'validity.html'}")


if __name__ == "__main__":
    main()
