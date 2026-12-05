"""Read the saved physics simulations used in the film."""

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def load_leaderboard(source, repo):
    rows = []
    for path in sorted(repo.glob(source)):
        summary = json.loads(path.read_text())
        rows.append({
            "model": summary.get("model", path.parent.name),
            "survival": summary["survival"],
        })
    return sorted(rows, key=lambda row: -row["survival"])


def load_evidence(config):
    source = config["sources"]

    def load(path):
        return json.loads((REPO / path).read_text())

    case_ids = source["loadCases"]
    designs = {}
    for name, design in source["designs"].items():
        cases = {
            c["id"]: c for c in load(design["report"])["cases"] if c["id"] in case_ids
        }
        if cases.keys() != case_ids.keys() or any(c["method"] != "fem" for c in cases.values()):
            raise ValueError(f"Missing FEM case in {design['report']}")
        designs[name] = {"label": design["label"], "cases": cases}

    suite_path = REPO / source["suiteManifest"]
    suite = json.loads(suite_path.read_text())
    examples = {}
    for part, example in source["examples"].items():
        reference = suite["tasks"][part]["references"]["fragile"]
        report = json.loads((suite_path.parent / reference["result"]).read_text())
        case = next(c for c in report["cases"] if c["id"] == example["case"])
        examples[part] = {**example, "passed": case["checks"][example["check"]],
                          "nominalPass": report["nominal_pass"]}

    return {
        "designs": designs,
        "suiteCounts": suite["counts"],
        "examples": examples,
        "validation": load(source["validation"]),
        "leaderboard": load_leaderboard(source["leaderboard"], REPO),
    }


def load_images(config):
    source = config["sources"]
    heatmaps = {
        f"/figures/{design}-{case}.png": source["heatmaps"].format(design=design, case=case)
        for design in source["designs"]
        for case in source["loadCases"]
    }
    paths = {**heatmaps, **{
        f"/figures/{part}.png": example["figure"] for part, example in source["examples"].items()
    }}
    return {url: ("image/png", (REPO / path).read_bytes()) for url, path in paths.items()}
