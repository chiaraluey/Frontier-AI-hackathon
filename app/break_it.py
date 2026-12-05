"""Offline fixtures for the interactive stress lab."""

import json
from functools import lru_cache
from pathlib import Path

from realdata.grader import AUDIT_JS
from realdata.stress import SAMPLE, _deals_of_count, _name_of_length

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "break-it.html": "text/html",
    "break-it.css": "text/css",
    "break-it.js": "text/javascript",
}
DESIGNS = {
    "robust": ("Robust reference", "realdata/refs/pipeline_robust.html"),
    "fragile": ("Fragile reference", "realdata/refs/pipeline_fragile.html"),
    "first": ("GPT‑5.2 · first", "results/design/pipeline_openai_gpt-5.2__tickets__run1/round_0.html"),
    "final": ("GPT‑5.2 · final", "results/design/pipeline_openai_gpt-5.2__tickets__run1/round_2.html"),
}


@lru_cache(maxsize=1)
def data():
    return json.dumps({
        "audit": AUDIT_JS,
        "sample": SAMPLE["deals"],
        "pool": _deals_of_count(5000)["deals"],
        "names": [_name_of_length(n) for n in range(10, 301)],
        "designs": {key: {"label": title, "html": (ROOT / path).read_text()}
                    for key, (title, path) in DESIGNS.items()},
    }, separators=(",", ":"))
