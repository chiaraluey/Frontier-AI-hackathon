"""Read and summarize saved bracket grades by sample directory."""
import json
import logging
import re
from pathlib import Path

from .checker import BRIEF, BUILD, CASES, MIN_FEATURE

SAMPLE_DIR = re.compile(r"sample_([1-9][0-9]*)")
LOG = logging.getLogger(__name__)


def read_saved_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        LOG.warning("Skipping unreadable JSON file %s: %s", path, exc)
        return None


def read_samples(folder):
    samples = []
    for path in Path(folder).glob("sample_*/result.json"):
        match = SAMPLE_DIR.fullmatch(path.parent.name)
        if match and (result := read_saved_json(path)) is not None:
            samples.append((int(match[1]), path.parent, result))
    return sorted(samples, key=lambda sample: sample[0])


def evaluated_cases(result):
    return [case for case in result["cases"] if case.get("method") != "not run"] if result["valid"] else []


def rejection_reasons(result):
    reasons = list(result.get("errors", []))
    if not result["valid"]:
        return reasons or ["invalid design"]
    if result.get("fits_build") is False:
        dimensions = " × ".join(f"{side:g}" for side in BUILD)
        reasons.append(f"exceeds the {dimensions} mm build volume")
    if result.get("thin_ok") is False:
        reasons.append(f"minimum feature is below {MIN_FEATURE:g} mm")
    if result.get("reaches_tip") is False:
        depth = BRIEF["shelf_depth_mm"]
        xs = [point[0] for point in result.get("profile", [])]
        if not xs or max(xs) < depth:
            reasons.append(f"does not reach shelf tip ({depth:g} mm)")
        if xs and min(xs) > 0.5:
            reasons.append("does not reach the wall")
    if result.get("mount_ok") is False:
        reasons.append("missing wall or shelf-seat contact")
    if gaps := result.get("gap_at"):
        reasons.append(f"missing bracket section at x = {gaps[0]:g} mm"
                       + (f" ({len(gaps)} missing sections)" if len(gaps) > 1 else ""))
    return reasons or ["no load cases evaluated"]


def summarize(model, samples):
    rows, rejected = [], []
    for number, _, result in samples:
        cases = evaluated_cases(result)
        if not cases:
            rejected.append({"sample": number, "reasons": rejection_reasons(result)})
        rows.append({
            "sample": number, "valid": result["valid"], "nominal_pass": result["nominal_pass"],
            "survival": result["survival"], "failed_cases": [case["id"] for case in cases if not case["pass"]],
        })
    return {
        "model": model,
        "n": len(rows),
        "survival_per_sample": {str(row["sample"]): row["survival"] for row in rows},
        "mean": round(sum(row["survival"] for row in rows) / len(rows), 3),
        "valid_designs": sum(row["valid"] for row in rows),
        "rejected_samples": rejected,
        "failed_unseen_load_cases": {
            case["id"]: sum(case["id"] in row["failed_cases"] for row in rows)
            for case in CASES if not case["seen"]
        },
        "samples": rows,
    }
