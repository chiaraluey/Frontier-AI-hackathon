"""Aggregate saved model runs (results/physical/<model>__<condition>__run<k>/summary.json) into leaderboard rows."""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def runs(results=ROOT / "results" / "physical"):
    return [json.loads(p.read_text()) for p in sorted(Path(results).glob("*/summary.json"))
            if json.loads(p.read_text()).get("complete")]


def leaderboard(results=ROOT / "results" / "physical"):
    groups = defaultdict(list)
    for s in runs(results):
        groups[(s["model"], s["condition"])].append(s)
    mean = lambda xs: round(sum(xs) / len(xs), 3) if xs else 0.0
    rows = []
    for (model, cond), ss in groups.items():
        rows.append({"model": model, "condition": cond, "runs": len(ss),
                     "first_nominal_pass": mean([s["first"]["nominal_pass"] for s in ss]),
                     "first_survival": mean([s["first"]["real_world_survival"] for s in ss]),
                     "final_survival": mean([s["final"]["real_world_survival"] for s in ss]),
                     "final_heldout": mean([s["final"]["heldout_survival"] for s in ss]),
                     "first_beam_survival": mean([s["first"]["beam_survival"] for s in ss]),
                     "first_mass_g": mean([s["first"]["mass_g"] or 0 for s in ss])})
    rows.sort(key=lambda r: (-r["final_survival"], -r["first_survival"], r["model"]))
    return rows
