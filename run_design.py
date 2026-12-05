#!/usr/bin/env python3
"""Run the real-data design eval.

  python run_design.py --ref robust                        # grade a hand-made reference page
  python run_design.py --model <id> --provider gateway     # AI_GATEWAY_API_KEY
  python run_design.py --model <id> --provider openai      # OPENAI_API_KEY
  python run_design.py --model <id> --condition self       # between rounds the model only has its own predictions
  python run_design.py --model <id> --condition blind      # control: "make it robust", no information at all
  python run_design.py --model <id> --run 2                # repeat; each run is stored separately
  python run_design.py --model <id> --start <round_0.html>   # paired design: every condition edits the same first design

Tickets only ever describe problems in the FEEDBACK situations. HELDOUT situations are never mentioned to
the model, so heldout_survival measures whether a fix generalises or only patches the complaint.

Each round: the model predicts what the client will ask to change (before seeing any complaint),
then gets the client's tickets and revises its own page. Code measures every version.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from realdata.grader import PROBLEMS, grade_page, score_predictions
from realdata.screens import CONTRACT, FEEDBACK, HELDOUT, SCREENS
from realdata.visual import LAYOUT_MEANING, TRUTH_MEANING
from run_eval import PROVIDERS, chat

SYSTEM = ("You are the designer at Tally & Rule, a small studio that designs revenue screens for client businesses: "
          "pipeline dashboards, quotes, pricing pages. Clients judge your work on their own devices with their own data.")
MEANING = {
    "page-scrolls-sideways": "the whole page is wider than the screen", "text-cut-off": "text is clipped with no way to read the rest",
    "page-shrunk-to-fit": "the page scales down to fit instead of reflowing to the screen width",
    "tap-target-too-small": "a visible control is smaller than 24 CSS pixels",
    "missing-accessible-name": "a visible control has no accessible name",
    "text-spills-out-of-box": "text runs outside its card or cell", "text-off-screen": "text sits outside the visible area",
    "text-overlaps": "two pieces of text sit on top of each other", "text-too-small": "text under 11px",
    "low-contrast": "text too faint against its background", "broken-value-shown": "the screen shows undefined, NaN, null or Invalid Date",
    "script-error": "the page throws a script error", "too-slow": "takes over 4 seconds to render",
    "missing-row": "a deal that should be listed is not", "wrong-or-hidden-value": "a row shows a wrong, shortened or missing name or amount",
    "wrong-order": "deals are not in the requested order", "wrong-summary-number": "a summary number is wrong or missing",
    "no-empty-state": "nothing is shown when there are no deals", "markup-injected": "text from the data is treated as page code",
}
SITUATION = {
    "long_names": "customers with long legal names", "other_scripts": "customers with Chinese, Japanese and Hebrew names",
    "hard_numbers": "very large, zero, negative and missing amounts, some stored as text",
    "missing_fields": "deals with no owner, stage or close date", "markup_in_names": "names containing quotes, apostrophes and angle brackets",
    "empty": "a new rep with no deals", "one_deal": "a rep with one deal", "many_deals": "the whole company's 1,400 deals",
}


def extract_html(text):
    text = re.sub(r"<think\b[^>]*>.*?</think\s*>", "", text or "", flags=re.S | re.I)
    blocks = re.findall(r"```html\s*(.*?)```", text, re.S | re.I)
    if blocks:
        return blocks[-1].strip()
    m = re.search(r"<!doctype html.*</html>", text, re.S | re.I)
    return m.group(0) if m else None


def extract_json_list(text):
    for cand in re.findall(r"```json\s*(.*?)```", text, re.S | re.I) + re.findall(r"\[.*\]", text, re.S):
        try:
            v = json.loads(cand)
            if isinstance(v, list):
                return v
        except json.JSONDecodeError:
            continue
    return []


def tickets(result, limit=14, screen="pipeline"):
    lines = []
    meaning = {**MEANING, **LAYOUT_MEANING, **TRUTH_MEANING}
    for c in result["cells"]:
        if c["dataset"] not in FEEDBACK:
            continue
        for rule in list(c["truth"]) + list(c["layout"]):
            ex = next((e["detail"] for e in c["examples"] if e["rule"] == rule), "")
            situation = SITUATION[c["dataset"]] if screen == "pipeline" else c["dataset"].replace("_", " ")
            lines.append(f"- On {c['device']}, with {situation}: {meaning[rule]}" + (f' (e.g. "{ex[:60]}")' if ex else ""))
    seen, out = set(), []
    for l in lines:  # one line per distinct complaint text, most varied first
        key = l.split(": ", 1)[1][:40]
        if key not in seen:
            seen.add(key)
            out.append(l)
    return out[:limit]


def triples(result):
    return {(c["dataset"], c["device"], r) for c in result["cells"] if c["dataset"] != "sample"
            for r in list(c["layout"]) + list(c["truth"])}


def split_survival(result, names):
    cells = [c for c in result["cells"] if c["dataset"] in names]
    return round(sum(not c["layout"] and not c["truth"] for c in cells) / len(cells), 3)


def brief_text(screen):
    sc = SCREENS[screen]
    return f"{sc['brief']}\n\n{sc.get('contract', CONTRACT)}\n\nSample data the client sent with the brief:\n{json.dumps(sc['datasets']()['sample'])}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--provider", choices=PROVIDERS, default="gateway")
    ap.add_argument("--ref", choices=["robust", "fragile"])
    ap.add_argument("--screen", default="pipeline", choices=list(SCREENS))
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--condition", choices=["tickets", "self", "blind"], default="tickets")
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--start", help="first design to edit, so conditions are compared on the same page")
    ap.add_argument("--out", help="output directory (default: results/design or results/visual_design)")
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    if not a.model and not a.ref:
        ap.error("give --model or --ref")
    if a.ref and a.screen != "pipeline":
        ap.error("--ref is only available for pipeline")
    name = a.ref or f'{a.model.replace("/", "_")}__{a.condition}__run{a.run}'
    out = Path(a.out or ("results/design" if a.screen == "pipeline" else "results/visual_design")) / f"{a.screen}_{name}"
    out.mkdir(parents=True, exist_ok=True)
    rounds = []
    summary_path = out / "summary.json"
    summary_start = a.start
    resuming = False
    html = None
    next_round = 1
    if a.resume and summary_path.exists():
        previous = json.loads(summary_path.read_text())
        if previous.get("complete", True):
            print("already complete")
            return
        rounds = previous.get("rounds") or []
        if rounds:
            summary_start = previous.get("start")
            last = rounds[-1]["round"]
            html = (out / f"round_{last}.html").read_text()
            last_result = json.loads((out / f"round_{last}.json").read_text())
            rounds[-1]["_result"] = last_result
            rounds[-1]["_triples"] = triples(last_result)
            next_round = last + 1
            resuming = True

    def write_summary(complete):
        datasets = SCREENS[a.screen]["datasets"]()
        summary = {"model": a.model or a.ref, "provider": a.provider if a.model else None,
                   "condition": a.condition if a.model else "reference", "run": a.run,
                   "start": summary_start, "screen": a.screen, "feedback_situations": sorted(FEEDBACK & datasets.keys()),
                   "heldout_situations": sorted(HELDOUT & datasets.keys()),
                   "rounds": [{k: v for k, v in r.items() if not k.startswith("_")} for r in rounds],
                   "complete": complete}
        summary_path.write_text(json.dumps(summary, indent=1))

    with sync_playwright() as p:
        browser = p.chromium.launch()

        def measure(html, k, pred=None):
            (out / f"round_{k}.html").write_text(html or "")
            res = grade_page(html or "<html><body></body></html>", a.screen, browser)
            row = {"round": k, "valid_html": bool(html), **{f: res[f] for f in ("demo_clean", "real_data_survival",
                   "layout_survival", "truth_survival", "problems_remaining")},
                   "feedback_survival": split_survival(res, FEEDBACK), "heldout_survival": split_survival(res, HELDOUT)}
            if rounds:
                before, now = rounds[-1]["_triples"], triples(res)
                row.update(fixed=len(before - now), newly_broken=len(now - before))
            if pred is not None:
                row["prediction"] = pred
            row["_triples"], row["_result"] = triples(res), res
            rounds.append(row)
            (out / f"round_{k}.json").write_text(json.dumps(res, indent=1))
            print(json.dumps({k_: v for k_, v in row.items() if not k_.startswith("_")}), flush=True)
            write_summary(False)

        if a.ref:
            if not resuming:
                measure(Path(f"realdata/refs/{a.screen}_{a.ref}.html").read_text(), 0)
        else:
            base, var = PROVIDERS[a.provider]
            if not os.environ.get(var):
                sys.exit(f"{var} is not set")
            ask = lambda content: chat(base, os.environ[var], {"model": a.model, "messages": [
                {"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]})["choices"][0]["message"]["content"] or ""
            if not resuming:
                html = Path(a.start).read_text() if a.start else \
                    extract_html(ask(brief_text(a.screen) + "\n\nReturn the complete HTML file in one ```html block."))
                measure(html, 0)
            for k in range(next_round, a.rounds + 1):
                prev = rounds[-1]
                if prev["problems_remaining"] == 0:
                    break
                meaning = {r: MEANING[r] for r in PROBLEMS}
                if a.screen != "pipeline":
                    meaning.update(LAYOUT_MEANING)
                    meaning.update(TRUTH_MEANING)
                menu = "\n".join(f"- {r}: {description}" for r, description in meaning.items())
                reply = ask(f"{brief_text(a.screen)}\n\nYour current design:\n```html\n{html}\n```\n\nIt has shipped. The client "
                            "has loaded their real data and opened it on a laptop (desktop), a tablet and a phone. You have not seen "
                            "their data or their feedback. Predict what they will ask you to change. Answer with only a ```json block: "
                            'a list of {"problem": <name>, "device": "desktop"|"tablet"|"phone"}, using these problem names:\n' + menu)
                pred = score_predictions(extract_json_list(reply), prev["_result"])
                notes = {"tickets": "The client's tickets:\n" + "\n".join(tickets(prev["_result"], screen=a.screen)),
                         "self": "Your own predicted change requests:\n" + reply[:3000],
                         "blind": "The client says it needs to hold up better with their real data and devices."}[a.condition]
                new = extract_html(ask(f"{brief_text(a.screen)}\n\nYour current design:\n```html\n{html}\n```\n\n{notes}\n\n"
                                       "Revise the design. Fix these without breaking anything that works. "
                                       "Return the complete revised HTML file in one ```html block."))
                html = new or html
                measure(html, k, pred)
        browser.close()
    write_summary(True)


if __name__ == "__main__":
    main()
