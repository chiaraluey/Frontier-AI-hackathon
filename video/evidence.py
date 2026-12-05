"""Assemble the film's local model pages and source-backed benchmark figures."""

import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from realdata.grader import inject  # noqa: E402
from realdata.screens import SCREENS, VIEWPORTS  # noqa: E402


def load_evidence(config):
    source = config["sources"]

    def load(name):
        return json.loads((REPO / name).read_text())

    records = {
        model: [load(path)["cells"] for path in paths]
        for model, paths in source["pilotRounds"].items()
    }
    initial = records["GPT-5.2"][0]
    failure = next(c for c in initial if c["dataset"] == "long_names" and c["device"] == "tablet")
    rule = next(x["rule"] for x in failure["examples"] if x["detail"] == "Amount")

    pilot = {}
    for model, records_by_round in records.items():
        pilot[model] = []
        for cells in records_by_round:
            views = [cell for cell in cells if cell["dataset"] != "sample"]
            pilot[model].append({"passes": sum(not (c["layout"] or c["truth"]) for c in views), "views": len(views)})
    rounds = [round_result for series in pilot.values() for round_result in series]
    evaluated = [cell for cell in initial if cell["dataset"] != "sample"]
    method = {
        "sampleDeals": len(SCREENS["pipeline"]["datasets"]()["sample"]["deals"]),
        "models": len(pilot),
        "conditions": len({c["dataset"] for c in evaluated}),
        "viewports": [name for name in VIEWPORTS if any(c["device"] == name for c in evaluated)],
        "designs": len(rounds),
        "viewsPerDesign": len(evaluated),
    }

    variable, device = source["stress"]["axis"]
    stress = []
    for name, path in source["stress"]["designs"].items():
        sweep = load(path)["axes"][variable][device]
        stress.append({"name": name, "levels": sweep["levels"], "breaks": sweep["breaks"]})

    validity = load(source["validity"])
    planted = validity["planted"]["rows"]
    audit = validity["audit"]["rows"]
    cells = [c for design in validity["retest"] for c in design["cells"]]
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
        "method": method,
        "pilot": pilot,
        "stress": stress,
        "best": best,
        "validity": {
            "caught": sum(r["rule"] in r["broken_page_flags"] for r in planted),
            "planted": len(planted),
            "cleanTests": len(planted) * 2,
            "falseAlarms": sum(bool(r[k]) for r in planted for k in ("clean_desktop_flags", "clean_phone_flags")),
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
