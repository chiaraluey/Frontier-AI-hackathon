"""Re-grade saved dashboards against the v2 situation and viewport suite."""
from collections import Counter
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

from .grader import grade_page
from .screens import FEEDBACK, HELDOUT, SCREENS, V2_NEW_HELDOUT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v2"
CONDITIONS = {"tickets", "self", "blind"}
SITUATION_GROUPS = {
    "v1_feedback": FEEDBACK,
    "v1_heldout": HELDOUT,
    "new_heldout": V2_NEW_HELDOUT,
}


def _model_from_dir(name):
    name = name.removeprefix("pipeline_").split("__", 1)[0]
    if "_" in name and "/" not in name:
        owner, model = name.split("_", 1)
        return f"{owner}/{model}"
    return name


def _metadata(path):
    parts = path.parts
    folder = path.parent.name
    summary_path = path.parent / "summary.json"
    summary = json.loads(summary_path.read_text()) if summary_path.is_file() else {}
    round_match = re.fullmatch(r"round_(\d+)", path.stem)
    round_number = int(round_match.group(1)) if round_match else None

    if "refs" in parts or folder in {"pipeline_robust", "pipeline_fragile"}:
        return {"model": folder.removeprefix("pipeline_"), "condition": "reference", "run": None,
                "round": round_number if round_number is not None else 0}
    if "bestofn" in parts:
        model = summary.get("model") or _model_from_dir(folder)
        sample_match = re.fullmatch(r"sample_(\d+)", path.stem)
        return {"model": model, "condition": "bestofn", "run": 1, "round": None,
                "sample": int(sample_match.group(1)) if sample_match else None}

    model = summary.get("model") or _model_from_dir(folder)
    if "/" not in model and "_" in model:
        model = _model_from_dir(model)
    condition = summary.get("condition")
    run = summary.get("run")
    if "design_pilot" in parts:
        condition = condition if condition in CONDITIONS else "tickets"
        run = run if run is not None else "pilot"
    elif condition not in CONDITIONS:
        condition = "tickets"
    return {"model": model, "condition": condition, "run": run, "round": round_number}


def _source_json(path, metadata):
    sidecar = path.with_suffix(".json")
    if sidecar.is_file():
        return sidecar
    if metadata["condition"] == "reference":
        candidate = ROOT / "results" / "design" / f"pipeline_{metadata['model']}" / "round_0.json"
        if candidate.is_file():
            return candidate
    return None


def _output_path(path):
    if path.parts[0] == "results":
        relative = path.relative_to("results")
    else:
        relative = Path("refs") / path.relative_to(Path("realdata") / "refs")
    return OUT / relative.with_suffix(".json")


def _inputs():
    paths = set(ROOT.glob("results/design*/**/round_*.html"))
    paths.update(ROOT.glob("results/bestofn/*/sample_*.html"))
    paths.update(ROOT.glob("realdata/refs/pipeline_*.html"))
    prefixes = tuple(f"{screen}_" for screen in SCREENS if screen != "pipeline")
    return sorted(path.relative_to(ROOT) for path in paths
                  if path.is_file() and not path.parent.name.startswith(prefixes))


def _clean(cell):
    return not any(rule != "too-slow" for rule in cell["layout"]) and not cell["truth"]


def _survival(cells):
    return round(sum(_clean(cell) for cell in cells) / len(cells), 3) if cells else None


def _row(path, metadata, result, v1):
    cells = result["cells"]
    real = [cell for cell in cells if cell["dataset"] != "sample"]
    situations = {
        name: _survival([cell for cell in real if cell["dataset"] in names])
        for name, names in SITUATION_GROUPS.items()
    }
    conditions = {
        device: _survival([cell for cell in real if cell["device"] == device])
        for device in dict.fromkeys(cell["device"] for cell in cells)
    }
    rule_counts = Counter()
    for cell in cells:
        rule_counts.update(cell["layout"])
        rule_counts.update(cell["truth"])
    row = {
        "path": path.as_posix(),
        **metadata,
        "v1_real_data_survival": v1.get("real_data_survival"),
        "v2_suite_survival": result["suite_survival"],
        "v2_heldout_survival": result["heldout_survival_v2"],
        "v2_situation_survival": situations,
        "v2_condition_survival": conditions,
        "v2_rule_counts": dict(sorted(rule_counts.items())),
    }
    return row


def _write_summary(rows, complete):
    summary = {"suite": "v2", "complete": complete, "count": len(rows), "rows": rows}
    path = OUT / "summary.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    temporary.replace(path)


def main():
    paths = _inputs()
    rows = []
    _write_summary(rows, complete=False)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for index, path in enumerate(paths, 1):
                html = path.read_text()
                metadata = _metadata(path)
                result = grade_page(html, browser=browser, suite="v2")
                source_json = _source_json(path, metadata)
                v1 = json.loads(source_json.read_text()) if source_json else {}
                row = _row(path, metadata, result, v1)
                output = _output_path(path)
                output.parent.mkdir(parents=True, exist_ok=True)
                payload = {"source": path.as_posix(), **metadata, **result}
                output.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
                rows.append(row)
                _write_summary(rows, complete=False)
                print(f"[{index}/{len(paths)}] {path} -> {output}", flush=True)
        finally:
            browser.close()
    _write_summary(rows, complete=True)
    print(f"Completed v2 regrade: {len(rows)} designs; summary={OUT / 'summary.json'}", flush=True)


if __name__ == "__main__":
    main()
