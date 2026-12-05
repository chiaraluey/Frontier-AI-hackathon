"""Re-grade every saved design with the current checker, so all numbers come from one checker version.

  python regrade.py results/design results/design_pilot

Prediction scores are kept from the original run: the raw predictions are not stored, and the prediction was made
before the model saw any measurement, so it does not depend on the checker version except through its targets.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from realdata.grader import grade_page
from realdata.screens import FEEDBACK, HELDOUT
from run_design import split_survival, triples

FIELDS = ("demo_clean", "real_data_survival", "layout_survival", "truth_survival", "problems_remaining")


def regrade_dir(d, browser):
    summary = json.loads((d / "summary.json").read_text())
    old = {r["round"]: r for r in summary["rounds"]}
    rows, prev = [], None
    for k in sorted(old):
        html = (d / f"round_{k}.html").read_text()
        res = grade_page(html or "<html><body></body></html>", summary.get("screen", "pipeline"), browser)
        (d / f"round_{k}.json").write_text(json.dumps(res, indent=1))
        row = {"round": k, "valid_html": old[k].get("valid_html", bool(html)), **{f: res[f] for f in FIELDS},
               "feedback_survival": split_survival(res, FEEDBACK), "heldout_survival": split_survival(res, HELDOUT)}
        now = triples(res)
        if prev is not None:
            row.update(fixed=len(prev - now), newly_broken=len(now - prev))
        if "prediction" in old[k]:
            row["prediction"] = old[k]["prediction"]
        rows.append(row)
        prev = now
    summary["rounds"], summary["regraded"] = rows, True
    (d / "summary.json").write_text(json.dumps(summary, indent=1))
    return [(r["round"], r["real_data_survival"], old[r["round"]]["real_data_survival"]) for r in rows]


if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch()
        for root in sys.argv[1:]:
            for d in sorted(Path(root).glob("*/")):
                if (d / "summary.json").exists():
                    print(d.name, regrade_dir(d, b), flush=True)
        b.close()
