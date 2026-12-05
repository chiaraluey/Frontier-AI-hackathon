"""Measure where a design first breaks along controlled data axes."""

import argparse
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter
from copy import deepcopy
from pathlib import Path

from playwright.sync_api import sync_playwright

from .grader import audit_cell, truth_problems
from .screens import NAMES, SCREENS, VIEWPORTS

NAME_LENGTHS = [10, 20, 30, 40, 60, 80, 100, 140, 200, 300]
AMOUNT_DIGITS = list(range(3, 16))
DEAL_COUNTS = [1, 2, 5, 8, 10, 50, 200, 1000, 5000]
WIDTHS = [1280, 1024, 900, 768, 600, 480, 414, 375, 320]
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
    sample = SAMPLE["deals"]
    return {"deals": [dict(sample[i % len(sample)], id=f"D-{i:04d}") for i in range(count)]}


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


def summarize_axis(points):
    base_layout = set(points[0]["layout"])
    for point in points:
        point["new_layout"] = sorted(set(point["layout"]) - base_layout)
        point["break"] = bool(point["new_layout"] or point["truth"])
    first_break = next((point["value"] for point in points if point["break"]), None)
    unbroken = sum(not point["break"] for point in points)
    return {"base": points[0]["value"], "first_break": first_break,
            "unbroken": unbroken, "yield": unbroken / len(points), "points": points}


def measure_axis(browser, html, axis, viewport):
    if axis == "name_length":
        levels = NAME_LENGTHS
    elif axis == "amount_digits":
        levels = AMOUNT_DIGITS
    elif axis == "deal_count":
        levels = DEAL_COUNTS
    elif axis == "width":
        levels = WIDTHS
    else:
        raise ValueError(f"unknown axis: {axis}")

    if axis != "width" and viewport not in ("phone", "desktop"):
        raise ValueError(f"invalid viewport for {axis}: {viewport}")

    points = []
    for level in levels:
        data = _data_for(axis, level)
        size = (level, 800) if axis == "width" else VIEWPORTS[viewport]
        seen = audit_cell(browser, html, data, size)
        points.append({"value": level, "viewport": size, "ms": seen["ms"],
                       "layout": dict(Counter(d["rule"] for d in seen["defects"])),
                       "truth": truth_problems(seen, EXPECT(data))})
    return summarize_axis(points)


def _round_number(path):
    round_match = re.fullmatch(r"round_(\d+)\.html", path.name)
    if not round_match:
        raise ValueError(f"expected a round_K.html file: {path}")
    return int(round_match.group(1))


def measure_design(browser, html_path):
    path = Path(html_path)
    round_number = _round_number(path)
    html_bytes = path.read_bytes()
    html = html_bytes.decode("utf-8")
    axes = {}
    for axis in ("name_length", "amount_digits", "deal_count"):
        axes[axis] = {
            viewport: measure_axis(browser, html, axis, viewport)
            for viewport in ("phone", "desktop")
        }
    axes["width"] = {"any": measure_axis(browser, html, "width", "any")}
    return {"design": path.parent.name, "round": round_number, "source": str(path),
            "sha256": hashlib.sha256(html_bytes).hexdigest(), "axes": axes}


def result_name(result):
    return f"{result['design']}__r{result['round']}.json"


def write_summary(output_dir, results, elapsed, chromium):
    columns = [
        ("name_length", "phone", "Name length · phone"),
        ("name_length", "desktop", "Name length · desktop"),
        ("amount_digits", "phone", "Amount digits · phone"),
        ("amount_digits", "desktop", "Amount digits · desktop"),
        ("deal_count", "phone", "Deal count · phone"),
        ("deal_count", "desktop", "Deal count · desktop"),
        ("width", "any", "Width"),
    ]
    lines = [
        "# Breaking-point stress sweep",
        "",
        f"{len(results)} HTML versions, Chromium {chromium}, measured serially in {elapsed:.1f} s.",
        "Cells show first failing tested level and yield (unbroken levels / all levels).",
        "— means no failure was observed. Baseline layout failures alone do not count as breaks.",
        "",
        "| Design | " + " | ".join(column[2] for column in columns) + " |",
        "|---|" + "|".join("---:" for _ in columns) + "|",
    ]
    for result in results:
        rendered = []
        for axis, viewport, _ in columns:
            curve = result["axes"][axis][viewport]
            first = curve["first_break"] if curve["first_break"] is not None else "—"
            rendered.append(f"{first} · {curve['unbroken']}/{len(curve['points'])}")
        name = f"{result['design'].removeprefix('pipeline_')} r{result['round']}"
        lines.append(f"| [{name}]({result_name(result)}) | " + " | ".join(rendered) + " |")

    yield_curves = {}
    for axis, viewport, _ in columns:
        curves = [result["axes"][axis][viewport]["points"] for result in results]
        series = []
        for points in zip(*curves):
            unbroken = sum(not point["break"] for point in points)
            series.append({"value": points[0]["value"], "unbroken": unbroken,
                           "yield": unbroken / len(points)})
        yield_curves.setdefault(axis, {})[viewport] = series
    lines.extend(["", "See [yield.json](yield.json) for the fraction of versions unbroken at each load."])
    (output_dir / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    (output_dir / "yield.json").write_text(json.dumps(
        {"designs": [result_name(result) for result in results], "chromium": chromium,
         "elapsed_seconds": round(elapsed, 2), "axes": yield_curves}, indent=2) + "\n")


def run_sweep(html_paths, output_dir):
    paths = [Path(path) for path in html_paths]
    if not paths:
        raise ValueError("provide at least one round_K.html file")
    labels = {(path.parent.name, _round_number(path)) for path in paths}
    if len(labels) != len(paths):
        raise ValueError("each input must have a distinct parent directory name and round number")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    results = []
    start = time.perf_counter()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        chromium = browser.version
        try:
            for index, path in enumerate(paths, 1):
                result = measure_design(browser, path)
                destination = output / result_name(result)
                destination.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
                results.append(result)
                print(f"[{index}/{len(paths)}] {destination.name}", flush=True)
        finally:
            browser.close()
    write_summary(output, results, time.perf_counter() - start, chromium)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=Path("results/stress"))
    args = parser.parse_args()
    run_sweep(args.html, args.out)


if __name__ == "__main__":
    main()
