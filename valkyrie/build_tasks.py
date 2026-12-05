#!/usr/bin/env python3
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from realdata.screens import FEEDBACK, HELDOUT, V2_NEW_HELDOUT
from run_design import brief_text

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(__file__).resolve().parent / "margin"
SITUATIONS = sorted(FEEDBACK | HELDOUT | V2_NEW_HELDOUT)

TASK_TOML = """schema_version = "1.4"
artifacts = []

[task]
name = "margin/{task_id}"
version = "1.0.0"
description = "Evaluate a sales pipeline dashboard against a held-out data situation."
authors = []
keywords = ["margin", "pipeline"]

[metadata]

[verifier]
timeout_sec = 600.0
environment_mode = "shared"
collect = []

[verifier.env]

[agent]
timeout_sec = 900.0

[environment]
network_mode = "public"
build_timeout_sec = 600.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
"""

DOCKERFILE = """FROM mcr.microsoft.com/playwright/python:v1.65.3-noble
RUN apt-get update && apt-get install -y --no-install-recommends fonts-noto-cjk fonts-noto-color-emoji && rm -rf /var/lib/apt/lists/*
WORKDIR /app
"""

GRADE = r'''#!/usr/bin/env python3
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
'''

METRIC = """# /// script
# dependencies = []
# ///

import argparse
import json
from pathlib import Path


def main(input_path: Path, output_path: Path):
    rewards = []
    for line in input_path.read_text().splitlines():
        reward = json.loads(line)
        if reward is None:
            rewards.append(0)
        elif len(reward) != 1:
            raise ValueError(f"Expected exactly one key in reward dictionary, got {len(reward)}")
        else:
            rewards.extend(reward.values())
    output_path.write_text(json.dumps({"mean": sum(rewards) / len(rewards) if rewards else 0}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-i", "--input-path", type=Path, required=True)
    parser.add_argument("-o", "--output-path", type=Path, required=True)
    args = parser.parse_args()
    main(args.input_path, args.output_path)
"""


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "dataset.toml").write_text(
        """[dataset]
name = "margin/pipeline"
version = "1.0.0"
description = "Margin v0.2 held-out dashboard evaluation."
authors = []
keywords = ["margin", "dashboard", "accessibility"]
tasks = []

[[files]]
path = "metric.py"
digest = "sha256:{digest}"
""".format(digest=hashlib.sha256(METRIC.encode()).hexdigest()),
        encoding="utf-8",
    )
    write(OUTPUT / "README.md", "# margin/pipeline\n\nMargin v0.2 dashboard evaluation tasks.\n")
    write(OUTPUT / "metric.py", METRIC)
    instruction = brief_text("pipeline") + "\n\nSave the complete single-file HTML page (inline CSS and JS, no network requests) to /app/dashboard.html."
    robust = ROOT / "realdata" / "refs" / "pipeline_robust.html"
    task_dirs = []

    for situation in SITUATIONS:
        task_id = f"pipeline-{situation}"
        task_dir = OUTPUT / task_id
        task_dirs.append(task_dir)
        write(task_dir / "instruction.md", instruction)
        write(task_dir / "task.toml", TASK_TOML.format(task_id=task_id))
        write(task_dir / "environment" / "Dockerfile", DOCKERFILE)
        write(task_dir / "tests" / "grade.py", GRADE)
        write(task_dir / "tests" / "test.sh", f'#!/bin/bash\nset -euo pipefail\npython3 /tests/grade.py "{situation}"\n')
        write(task_dir / "solution" / "solve.sh", '#!/bin/bash\nset -euo pipefail\ncp "$(dirname "$0")/robust.html" /app/dashboard.html\n')
        task_realdata = task_dir / "tests" / "realdata"
        if task_realdata.exists():
            shutil.rmtree(task_realdata)
        task_realdata.mkdir(parents=True, exist_ok=True)
        for filename in ("grader.py", "audit.js", "screens.py", "__init__.py"):
            shutil.copy2(ROOT / "realdata" / filename, task_realdata / filename)
        shutil.copytree(ROOT / "realdata" / "data", task_realdata / "data", dirs_exist_ok=True)
        shutil.copy2(robust, task_dir / "solution" / "robust.html")
        (task_dir / "tests" / "test.sh").chmod(0o755)
        (task_dir / "solution" / "solve.sh").chmod(0o755)

    subprocess.run(
        ["uvx", "--from", "harbor", "harbor", "dataset", "add", "--to", str(OUTPUT / "dataset.toml")]
        + [str(task_dir) for task_dir in task_dirs],
        check=True,
        cwd=ROOT,
    )
    print(f"built {len(task_dirs)} tasks in {OUTPUT}")


if __name__ == "__main__":
    main()
