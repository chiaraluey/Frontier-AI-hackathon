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
        for f in sorted(d.rglob("*.json")):
            try:
                data = json.loads(f.read_text())
            except (ValueError, OSError):
                continue
            for item in data if isinstance(data, list) else [data]:
                if not isinstance(item, dict):
                    continue
                profile, width = item.get("profile"), item.get("width")
                if not (isinstance(profile, list) and isinstance(width, (int, float)) and width > 0):
                    continue
                pts = [[float(x), float(z)] for x, z in profile]
                pts = [q for i, q in enumerate(pts) if q != pts[i - 1]]  # drop repeated / closing vertices
                if len(pts) < 3:
                    continue
                model = str(item.get("model") or d.name).split("/")[-1]
                tag = f"sample {item['sample']}" if item.get("sample") is not None else f.parent.name if f.stem == "result" else f.stem
                out.append({"name": f"{model} · {tag}", "profile": pts, "width": width,
                            "survival": item.get("survival")})
    return out


def main():
    designs = sim_designs()
    (ROOT / "app" / "sim_designs.json").write_text(json.dumps(designs))
    print(f"Wrote {len(designs)} AI designs to app/sim_designs.json")


if __name__ == "__main__":
    main()
