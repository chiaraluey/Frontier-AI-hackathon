"""Aggregation helpers for benchmark run summaries."""

import json
from collections import defaultdict
from pathlib import Path
from statistics import mean


METRICS = (
    "first_design_survival",
    "final_survival",
    "final_feedback_survival",
    "final_heldout_survival",
    "heldout_gain",
    "mean_prediction_f1",
    "newly_broken_total",
)


def _run_metrics(summary):
    rounds = summary.get("rounds") or []
    if not rounds:
        return None
    first, final = rounds[0], rounds[-1]
    predictions = [r["prediction"]["f1"] for r in rounds[1:]
                   if isinstance(r.get("prediction"), dict) and isinstance(r["prediction"].get("f1"), (int, float))]
    metrics = {
        "first_design_survival": first.get("real_data_survival"),
        "final_survival": final.get("real_data_survival"),
        "final_feedback_survival": final.get("feedback_survival"),
        "final_heldout_survival": final.get("heldout_survival"),
        "heldout_gain": (final["heldout_survival"] - first["heldout_survival"])
        if isinstance(final.get("heldout_survival"), (int, float))
        and isinstance(first.get("heldout_survival"), (int, float)) else None,
        "mean_prediction_f1": mean(predictions) if predictions else None,
        "newly_broken_total": sum(r.get("newly_broken", 0) for r in rounds if isinstance(r.get("newly_broken", 0), (int, float))),
    }
    return metrics


def leaderboard(results_dir):
    """Return per-model/condition aggregates from benchmark summary.json files."""
    groups = defaultdict(list)
    for path in Path(results_dir).rglob("summary.json"):
        if path.parent.name.startswith("pipeline_pasted_"):
            continue
        try:
            summary = json.loads(path.read_text())
            model, condition = summary["model"], summary["condition"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if condition in ("reference", "pasted") or summary.get("complete", True) is False:
            continue
        values = _run_metrics(summary)
        if values is not None:
            groups[(model, condition)].append(values)

    output = []
    for (model, condition), runs in sorted(groups.items()):
        row = {"model": model, "condition": condition, "n_runs": len(runs)}
        for metric in METRICS:
            values = [run[metric] for run in runs if isinstance(run.get(metric), (int, float))]
            if values:
                row[metric] = {
                    "mean": round(mean(values), 3),
                    "min": min(values),
                    "max": max(values),
                }
        output.append(row)
    return output
