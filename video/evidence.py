"""Assemble the film's local model pages and source-backed benchmark figures."""

import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from app.leaderboard import leaderboard  # noqa: E402
from realdata.grader import inject  # noqa: E402
from realdata.screens import SCREENS, VIEWPORTS  # noqa: E402


def load_evidence(config):
    source = config["sources"]

    def load(name):
        return json.loads((REPO / name).read_text())

    def pilot(paths):
        rounds = []
        for path in paths:
            views = [cell for cell in load(path)["cells"] if cell["dataset"] != "sample"]
            rounds.append({"passes": sum(not (c["layout"] or c["truth"]) for c in views), "views": len(views)})
        return rounds

    initial = load(source["gptRounds"][0])
    failure = next(c for c in initial["cells"] if c["dataset"] == "long_names" and c["device"] == "tablet")
    rule = next(x["rule"] for x in failure["examples"] if x["detail"] == "Amount")

    rows = leaderboard(REPO / source["leaderboard"]["input"])
    rows = [r for r in rows if "first_design_survival" in r and "final_survival" in r]
    rows.sort(key=lambda r: -r["final_survival"]["mean"])

    validity = load(source["validity"])
    planted = validity["planted"]["rows"]
    audit = validity["audit"]["rows"]
    cells = [c for design in validity["retest"] for c in design["cells"]]
    refs = validity["references"]["refs"]
    best = []
    for entry in source["bestOfN"]:
        summary = load(entry["source"])
        scores = {key: summary[key] for key in entry["scores"]}
        if scores != entry["scores"]:
            raise ValueError(f"Best-of-N scores disagree with {entry['source']}")
        best.append({"model": summary["model"], "n": summary["n"], **scores, "meanDecimals": entry["meanDecimals"]})
    return {
        "viewport": VIEWPORTS["tablet"],
        "rule": rule,
        "pilot": {"gpt": pilot(source["gptRounds"]), "muse": pilot(source["museRounds"])},
        "leaderboard": rows,
        "best": best,
        "validity": {
            "caught": sum(r["rule"] in r["broken_page_flags"] for r in planted),
            "planted": len(planted),
            "cleanTests": len(planted) * 2,
            "falseAlarms": sum(bool(r[k]) for r in planted for k in ("clean_desktop_flags", "clean_phone_flags")),
            "robust": refs["pipeline_robust"]["survival"],
            "fragile": refs["pipeline_fragile"]["survival"],
            "agreed": sum(r["checker"] == r["human"] for r in audit),
            "labeled": len(audit),
            "same": sum(c["same"] for c in cells),
            "regraded": len(cells),
        },
    }


def load_footage(config):
    datasets = SCREENS["pipeline"]["datasets"]()
    return {name: inject((REPO / clip["page"]).read_text(), datasets[clip["dataset"]])
            for name, clip in config["footage"].items()}
