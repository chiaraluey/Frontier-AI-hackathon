#!/usr/bin/env python3
"""List AI-model bracket designs in results/physical/<model>/*.json for the simulator's preset buttons."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PHYSICAL = ROOT / "results" / "physical"
SKIP = ("reference", "crosscheck", "suite")


def sim_designs(physical=PHYSICAL):
    out = []
    dirs = sorted(p for p in physical.iterdir() if p.is_dir() and p.name not in SKIP) if physical.exists() else []
    for d in dirs:
        for f in sorted(d.glob("*.json")):
            try:
                data = json.loads(f.read_text())
            except (ValueError, OSError):
                continue
            for item in data if isinstance(data, list) else [data]:
                if not isinstance(item, dict):
                    continue
                profile, width = item.get("profile"), item.get("width")
                if isinstance(profile, list) and len(profile) >= 3 and isinstance(width, (int, float)) and width > 0:
                    model = item.get("model") or d.name
                    out.append({"name": f"{model} · {f.stem}" if f.stem not in ("result", "design") else str(model),
                                "profile": profile, "width": width})
    return out


def main():
    designs = sim_designs()
    (ROOT / "app" / "sim_designs.json").write_text(json.dumps(designs))
    print(f"Wrote {len(designs)} AI designs to app/sim_designs.json")


if __name__ == "__main__":
    main()
