"""Measure where a design first breaks along controlled data axes."""

import argparse
import json
import random
import re
import unicodedata
from collections import Counter
from copy import deepcopy
from pathlib import Path

from playwright.sync_api import sync_playwright

from .grader import LAYOUT_RULES, audit_cell, truth_problems
from .screens import NAMES, SCREENS

NAME_LENGTHS = [10, 20, 30, 40, 60, 80, 100, 140, 200, 300]
AMOUNT_DIGITS = list(range(3, 16))
DEAL_COUNTS = [1, 2, 5, 8, 10, 50, 200, 1000, 5000]
WIDTHS = [1280, 1024, 900, 768, 600, 480, 414, 375, 320]
PHONE = (375, 812)
DESKTOP = (1280, 800)
IGNORED_LAYOUT_RULES = {"too-slow"}
PIPELINE = SCREENS["pipeline"]
SAMPLE = PIPELINE["datasets"]()["sample"]
EXPECT = PIPELINE["expect"]
GLEIF_NAMES = [record["name"] for records in NAMES.values() for record in records]
WORD_PATTERN = re.compile(r"[^\W\d_]+", re.UNICODE)


def _latin_words():
    words = []
    for name in GLEIF_NAMES:
        for word in WORD_PATTERN.findall(name):
            if all(unicodedata.category(char).startswith("L")
                   and "LATIN" in unicodedata.name(char, "") for char in word):
                words.append(word)
    return words


LATIN_WORDS = _latin_words()


def _name_of_length(length):
    if not LATIN_WORDS:
        raise ValueError("GLEIF data contains no Latin-script words")
    text = " ".join(LATIN_WORDS)
    pad = LATIN_WORDS[0]
    while len(text) < length:
        text += " " + pad
    name = text[:length].rstrip()
    if len(name) < length:
        needed = length - len(name)
        name += (pad * ((needed + len(pad) - 1) // len(pad)))[:needed]
    return name


def _deals_of_count(count):
    if count == 8:
        return deepcopy(SAMPLE)
    sample_deals = SAMPLE["deals"]
    rng = random.Random(0)
    deals = []
    for index in range(count):
        example = sample_deals[index % len(sample_deals)]
        deals.append({
            "id": f"D-{index:04d}",
            "company": GLEIF_NAMES[index % len(GLEIF_NAMES)],
            "owner": example["owner"],
            "stage": example["stage"],
            "amount": rng.randint(1000, 2_000_000),
            "close_date": example["close_date"],
        })
    return {"deals": deals}


def _data_for(axis, level):
    data = deepcopy(SAMPLE)
    if axis == "name_length":
        deal = next(deal for deal in data["deals"] if deal["id"] == "D-0000")
        deal["company"] = _name_of_length(level)
    elif axis == "amount_digits":
        deal = next(deal for deal in data["deals"] if deal["id"] == "D-0000")
        deal["amount"] = int("123456789012345"[:level])
    elif axis == "deal_count":
        data = _deals_of_count(level)
    return data


def measure_axis(browser, html, axis, viewport):
    if axis == "name_length":
        levels, base = NAME_LENGTHS, 10
    elif axis == "amount_digits":
        levels, base = AMOUNT_DIGITS, 3
    elif axis == "deal_count":
        levels, base = DEAL_COUNTS, 8
    elif axis == "width":
        levels, base = WIDTHS, 1280
        if viewport != "any":
            raise ValueError("the width axis uses viewport 'any'")
    else:
        raise ValueError(f"unknown axis: {axis}")

    if axis != "width" and viewport not in ("phone", "desktop"):
        raise ValueError(f"invalid viewport for {axis}: {viewport}")

    layout_rules_by_level = []
    truth_rules_by_level = []
    problem_counts = []

    for level in levels:
        data = _data_for(axis, level)
        size = (level, 800) if axis == "width" else PHONE if viewport == "phone" else DESKTOP
        seen = audit_cell(browser, html, data, size)
        layout_counts = Counter(
            defect["rule"] for defect in seen["defects"]
            if defect["rule"] in LAYOUT_RULES and defect["rule"] not in IGNORED_LAYOUT_RULES
        )
        truth_counts = truth_problems(seen, EXPECT(data))
        layout_names = set(layout_counts)
        truth_names = set(truth_counts)
        layout_rules_by_level.append(sorted(layout_names))
        truth_rules_by_level.append(sorted(truth_names))
        problem_counts.append(len(layout_names) + len(truth_names))

    base_index = levels.index(base)
    base_layout_rules = set(layout_rules_by_level[base_index])
    found_rules = [
        sorted(set(layout_rules) | set(truth_rules))
        for layout_rules, truth_rules in zip(layout_rules_by_level, truth_rules_by_level)
    ]
    new_rules_by_level = [
        sorted(set(truth_rules) | (set(layout_rules) - base_layout_rules))
        for layout_rules, truth_rules in zip(layout_rules_by_level, truth_rules_by_level)
    ]
    breaks = [
        bool(truth_rules or set(layout_rules) - base_layout_rules)
        for layout_rules, truth_rules in zip(layout_rules_by_level, truth_rules_by_level)
    ]

    first_break = next((index for index, value in enumerate(breaks) if value), None)
    if first_break == 0:
        yield_level = None
    elif first_break is None:
        yield_level = max(levels)
    else:
        yield_level = levels[first_break - 1]

    return {
        "levels": levels,
        "rules": found_rules,
        "layout_rules": layout_rules_by_level,
        "truth_problems": truth_rules_by_level,
        "problems": problem_counts,
        "new_rules": new_rules_by_level,
        "breaks": breaks,
        "yield": yield_level,
    }


def measure_design(browser, html_path):
    path = Path(html_path)
    html = path.read_text()
    round_match = re.fullmatch(r"round_(\d+)\.html", path.name)
    if not round_match:
        raise ValueError(f"expected a round_K.html file: {path}")
    axes = {}
    for axis in ("name_length", "amount_digits", "deal_count"):
        axes[axis] = {
            viewport: measure_axis(browser, html, axis, viewport)
            for viewport in ("phone", "desktop")
        }
    axes["width"] = {"any": measure_axis(browser, html, "width", "any")}
    return {"design": path.parent.name, "round": int(round_match.group(1)), "axes": axes}


def _identity(path):
    directory = path.parent.name
    if directory in ("pipeline_robust", "pipeline_fragile"):
        return directory.removeprefix("pipeline_"), "reference"
    if directory.startswith("pipeline_"):
        name = directory.removeprefix("pipeline_")
        if "__tickets__run" in name:
            model, run = name.rsplit("__tickets__run", 1)
            return model.replace("_", "/", 1), f"run{run}"
        run = "pilot" if path.parent.parent.name == "design_pilot" else "unknown"
        return name.replace("_", "/", 1), run
    return directory, "unknown"


def write_summary(output_dir, input_paths, results):
    columns = [
        ("name_length", "phone", "Name length · phone"),
        ("name_length", "desktop", "Name length · desktop"),
        ("amount_digits", "phone", "Amount digits · phone"),
        ("amount_digits", "desktop", "Amount digits · desktop"),
        ("deal_count", "phone", "Deal count · phone"),
        ("deal_count", "desktop", "Deal count · desktop"),
        ("width", "any", "Width · any"),
    ]
    lines = [
        "# Breaking-point stress sweep",
        "",
        "| Design | Model | Run | Round | " + " | ".join(column[2] for column in columns) + " |",
        "|---|---|---:|---:|" + "|".join("---:" for _ in columns) + "|",
    ]
    for path, result in zip(input_paths, results):
        model, run = _identity(Path(path))
        values = [
            result["axes"][axis][viewport]["yield"]
            for axis, viewport, _ in columns
        ]
        rendered = ["—" if value is None else str(value) for value in values]
        lines.append(
            f"| {result['design']} | {model} | {run} | {result['round']} | "
            + " | ".join(rendered) + " |"
        )

    surprises = []
    for path, result in zip(input_paths, results):
        for axis, viewports in result["axes"].items():
            for viewport, curve in viewports.items():
                if curve["breaks"] and curve["breaks"][0]:
                    surprises.append(f"{result['design']} round {result['round']} "
                                     f"{axis}/{viewport} breaks at its base level")
                if any(curve["breaks"][index - 1] and not curve["breaks"][index]
                       for index in range(1, len(curve["breaks"]))):
                    surprises.append(f"{result['design']} round {result['round']} "
                                     f"{axis}/{viewport} has a non-monotone break curve")
    if surprises:
        lines.extend(["", "## Notable curves", ""])
        lines.extend(f"- {note}" for note in surprises)

    (Path(output_dir) / "SUMMARY.md").write_text("\n".join(lines) + "\n")


def run_sweep(html_paths, output_dir):
    paths = [Path(path) for path in html_paths]
    if not paths:
        raise ValueError("provide at least one round_K.html file")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for index, path in enumerate(paths, 1):
                result = measure_design(browser, path)
                destination = output / f"{result['design']}__r{result['round']}.json"
                destination.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
                results.append(result)
                print(f"[{index}/{len(paths)}] {destination.name}", flush=True)
        finally:
            browser.close()
    write_summary(output, paths, results)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=Path("results/stress"))
    args = parser.parse_args()
    run_sweep(args.html, args.out)


if __name__ == "__main__":
    main()
