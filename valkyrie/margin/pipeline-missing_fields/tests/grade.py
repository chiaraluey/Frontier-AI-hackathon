#!/usr/bin/env python3
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

from playwright.sync_api import sync_playwright

from realdata.grader import audit_cell, truth_problems
from realdata.screens import RENDER_OPTIONS, SCREENS, SUITES


def write_result(reward, details):
    log_dir = Path(os.environ.get("VERIFIER_LOG_DIR", "/logs/verifier"))
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "reward.txt").write_text(f"{reward:.6f}\n")
    (log_dir / "details.json").write_text(json.dumps(details, ensure_ascii=False, indent=2) + "\n")


def grade(situation, html_path):
    html = html_path.read_text(encoding="utf-8", errors="replace") if html_path.is_file() else ""
    if not html or not re.search(r"<html\b", html, re.I):
        return 0.0, {"situation": situation, "views": 0, "clean": 0, "rule_counts": {}, "per_view": []}

    data = SCREENS["pipeline"]["datasets"](suite="v2")[situation]
    expected = SCREENS["pipeline"]["expect"](data, suite="v2")
    viewports = SUITES["v2"]["viewports"]
    per_view = []
    rule_counts = Counter()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for name, size in viewports.items():
                seen = audit_cell(browser, html, data, size, **RENDER_OPTIONS.get(name, {}))
                layout = sorted({d["rule"] for d in seen["defects"] if d["rule"] != "too-slow"})
                truth = truth_problems(seen, expected)
                problems = sorted(set(layout) | set(truth))
                rule_counts.update(layout)
                rule_counts.update(truth)
                per_view.append({"condition": name, "problems": problems, "clean": not problems})
        finally:
            browser.close()
    clean = sum(view["clean"] for view in per_view)
    details = {
        "situation": situation,
        "views": len(per_view),
        "clean": clean,
        "rule_counts": dict(sorted(rule_counts.items())),
        "per_view": per_view,
    }
    return clean / len(per_view), details


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: grade.py <situation>")
    situation = sys.argv[1]
    if situation not in SCREENS["pipeline"]["datasets"](suite="v2"):
        raise SystemExit(f"unknown situation: {situation}")
    html_path = Path(os.environ.get("MARGIN_HTML_PATH", "/app/dashboard.html"))
    reward, details = grade(situation, html_path)
    write_result(reward, details)
    print(f"{reward:.6f}")


if __name__ == "__main__":
    main()
