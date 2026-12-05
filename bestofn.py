#!/usr/bin/env python3
"""Best-of-N with the Margin checker as the reward: does picking by the checker on FEEDBACK situations
transfer to HELDOUT situations the selection never saw?

  MODAL_LLM_URL=... MODAL_LLM_KEY=... python bestofn.py --provider modal --model openai/gpt-oss-20b --n 8

Selection uses only feedback-situation survival (ties: clean on sample, then fewer problems). Reported:
held-out survival of sample 1 (a single try), the mean over all N, the checker's pick, and the best possible pick.
'too-slow' is ignored in these scores because it depends on machine load, not on the design.
"""
import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

from realdata.grader import grade_page
from realdata.screens import FEEDBACK, HELDOUT
from run_design import SYSTEM, brief_text, extract_html
from run_eval import PROVIDERS, chat


def survival(res, names):
    cells = [c for c in res["cells"] if c["dataset"] in names]
    ok = [not c["truth"] and not [r for r in c["layout"] if r != "too-slow"] for c in cells]
    return round(sum(ok) / len(ok), 3)


def problems_in(res, names):
    return sum(len(c["truth"]) + len([r for r in c["layout"] if r != "too-slow"])
               for c in res["cells"] if c["dataset"] in names)


def sample_clean(res):
    return all(not c["truth"] and not [r for r in c["layout"] if r != "too-slow"]
               for c in res["cells"] if c["dataset"] == "sample")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--provider", choices=PROVIDERS, default="modal")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--screen", default="pipeline")
    ap.add_argument("--out")
    ap.add_argument("--generate-only", action="store_true")
    a = ap.parse_args()
    base, var = PROVIDERS[a.provider]
    if not os.environ.get(var):
        sys.exit(f"{var} is not set")
    prefix = "" if a.screen == "pipeline" else f"{a.screen}_"
    root = a.out or ("results/bestofn" if a.screen == "pipeline" else "results/visual_bestofn")
    out = Path(root) / (prefix + a.model.replace("/", "_") + ("" if a.temperature == 1.0 else f"_t{a.temperature:g}"))
    out.mkdir(parents=True, exist_ok=True)
    prompt = brief_text(a.screen) + "\n\nReturn the complete HTML file in one ```html block."

    def generate(i):
        path = out / f"sample_{i}.html"
        if path.is_file() and path.stat().st_size:
            return path.read_text()
        reply = chat(base, os.environ[var], {"model": a.model, "temperature": a.temperature, "messages": [
            {"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]})
        html = extract_html(reply["choices"][0]["message"]["content"] or "") or ""
        path.write_text(html)
        path.with_suffix(".json").unlink(missing_ok=True)
        print("generated", i, len(html), flush=True)
        return html

    with ThreadPoolExecutor(a.n) as pool:
        pages = list(pool.map(generate, range(1, a.n + 1)))

    if a.generate_only:
        return

    rows = []
    with sync_playwright() as p:  # grading strictly one page at a time
        browser = p.chromium.launch()
        for i, html in enumerate(pages, 1):
            jpath = out / f"sample_{i}.json"
            if jpath.exists():
                res = json.loads(jpath.read_text())
            else:
                res = grade_page(html or "<html><body></body></html>", a.screen, browser)
                jpath.write_text(json.dumps(res, indent=1))
            rows.append({"sample": i, "valid_html": bool(html), "sample_clean": sample_clean(res),
                         "feedback": survival(res, FEEDBACK), "heldout": survival(res, HELDOUT),
                         "problems": res["problems_remaining"],
                         "selection_problems": problems_in(res, FEEDBACK | {"sample"})})
            print(json.dumps(rows[-1]), flush=True)
        browser.close()

    pick = max(rows, key=lambda r: (r["feedback"], r["sample_clean"], -r["selection_problems"], -r["sample"]))
    summary = {"model": a.model, "screen": a.screen, "n": a.n, "temperature": a.temperature, "samples": rows,
               "single_try_heldout": rows[0]["heldout"],
               "mean_heldout": round(sum(r["heldout"] for r in rows) / len(rows), 3),
               "checker_pick": pick["sample"], "checker_pick_heldout": pick["heldout"],
               "best_possible_heldout": max(r["heldout"] for r in rows),
               "valid_html": sum(r["valid_html"] for r in rows)}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "samples"}))


if __name__ == "__main__":
    main()
