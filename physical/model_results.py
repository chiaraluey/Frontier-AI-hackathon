"""Read and summarize saved bracket grades by sample directory."""
import json
import re
from pathlib import Path

from .checker import CASES

SAMPLE_DIR = re.compile(r"sample_([1-9][0-9]*)")


def read_samples(folder):
    samples = []
    for path in Path(folder).glob("sample_*/result.json"):
        match = SAMPLE_DIR.fullmatch(path.parent.name)
        if match and path.is_file():
            samples.append((int(match[1]), path.parent, json.loads(path.read_text())))
    return sorted(samples, key=lambda sample: sample[0])


def summarize(model, samples):
    rows = [
        {"sample": number, "valid": result["valid"], "nominal_pass": result["nominal_pass"],
         "survival": result["survival"],
         "failed_cases": [case["id"] for case in result["cases"] if not case["pass"]]}
        for number, _, result in samples
    ]
    return {
        "model": model,
        "n": len(rows),
        "survival_per_sample": {str(row["sample"]): row["survival"] for row in rows},
        "mean": round(sum(row["survival"] for row in rows) / len(rows), 3),
        "valid_designs": sum(row["valid"] for row in rows),
        "failed_unseen_load_cases": {
            case["id"]: sum(case["id"] in row["failed_cases"] for row in rows)
            for case in CASES if not case["seen"]
        },
        "samples": rows,
    }
