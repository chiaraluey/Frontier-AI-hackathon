"""Regenerate suite manifests, reference measurements and case heatmaps."""
import json
import math
from pathlib import Path

from matplotlib.collections import LineCollection
from matplotlib.colors import Normalize
import numpy as np

from .checker import CASES, MIN_SF
from .designs.suite_refs import REFERENCES
from .render import (
    CREAM, INK, MONO, PALETTE, RED, finish_plot, force_arrow, hatched_support,
    peak_marker, plot_cst_case, plot_setup, stress_scale,
)
from .suite import ANCHOR_CAPACITY_N, TASKS, evaluate

OUT = Path(__file__).resolve().parents[1] / "results" / "physical"


def case_title(case, title, sf):
    load = case["id"].replace("_", " ")
    return f"{title.upper()}  /  {load}  ·  {'PASS' if case['pass'] else 'FAIL'}  ·  SF {sf}"


def case_status(case):
    failures = ", ".join(check.replace("_", " ") for check, ok in case["checks"].items() if not ok)
    return f"FAILED: {failures}" if failures else "ALL CHECKS PASSED"


def stress_captions(task, case, title):
    allow = case["allowable_mpa"]
    yield_sf = allow * MIN_SF / case["peak_mpa"]
    if task == "wall_hook":
        other_sf, other_rule = ANCHOR_CAPACITY_N / case["anchor_tension_n"], "anchor pullout"
    else:
        other_sf = case["buckling_sf"] if case["buckling_sf"] is not None else math.inf
        other_rule = "buckling"
    sf, rule = (other_sf, other_rule) if other_sf < yield_sf else (yield_sf, "yield")
    subtitle = f"RED: ABOVE {allow:.1f} MPa  |  SF: {rule}  |  {case_status(case)}"
    return case_title(case, title, f"{sf:.2f}"), subtitle


def plot_stress(task, field, case, path, title):
    heading, subtitle = stress_captions(task, case, title)
    allow = case["allowable_mpa"]
    if task == "wall_hook":
        plot_cst_case(field, allow, (60, 0), case["force_n"], path, heading, subtitle,
                      outward=case.get("outward_n", 0))
        return

    fig, ax = plot_setup(heading, subtitle)
    xy, stress = field["xy"], field["stress"]
    bars = xy[field["members"]]
    lines = LineCollection(bars, cmap=PALETTE, norm=Normalize(0, allow), linewidths=4, capstyle="round")
    lines.set_array(stress)
    ax.add_collection(lines)
    over = stress > allow
    if over.any():
        ax.add_collection(LineCollection(bars[over], colors=RED, linewidths=4, capstyle="round"))
    for i, marker in ((0, "^"), (200, "o")):
        hatched_support(ax, (i - 6, -11), 12, 5)
        ax.scatter(i, -3, marker=marker, s=45, facecolor=CREAM, edgecolor=INK, zorder=3)
    peak_idx = int(np.argmax(stress))
    top = float(xy[:, 1].max())
    peak_marker(ax, bars[peak_idx].mean(0), stress[peak_idx],
                allow * MIN_SF / stress[peak_idx], (0, 200, top))
    force = case["force_n"]
    force_arrow(ax, f"{'±' if case.get('cyclic') else ''}{force:.1f} N", (100, 0), (100, top + 12))
    ax.set(xlim=(-14, 214), ylim=(min(-14, float(xy[:, 1].min())), top + 22))
    stress_scale(fig, ax, lines, "Absolute axial stress (MPa)")
    finish_plot(fig, path)


def plot_stand(case, path, title):
    xmin, xmax, ymin, ymax = case["support_mm"]
    cx, cy = case["com_mm"]
    rx, ry = case["reaction_mm"]
    tap = math.hypot(case["force_n"], case.get("side_n", 0))
    subtitle = f"TOP VIEW  |  SUPPORT POLYGON  |  FLOOR REACTION MARGIN {case['tap_margin_mm']:+.1f} mm  |  {case_status(case)}"
    fig, ax = plot_setup(case_title(case, title, "n/a"), subtitle, y_label="y (mm)", colorbar=False)
    hatched_support(ax, (xmin, ymin), xmax - xmin, ymax - ymin)
    ax.scatter(cx, cy, marker="+", color=INK, s=69, zorder=3)
    ax.annotate("COM projection" if tap else "COM / floor reaction", (cx, cy), (-7, -12),
                textcoords="offset points", ha="right", fontsize=8, **MONO)
    if tap:
        ax.annotate("", (rx, ry), (cx, cy), arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 1.3})
        ax.scatter(rx, ry, color=INK if case["checks"]["tap_tipping"] else RED, s=36, zorder=4)
        ax.annotate(f"floor reaction · {tap:.2f} N tap", (rx, ry), (5, 9), textcoords="offset points",
                    ha="left" if rx < (xmin + xmax) / 2 else "right", fontsize=8, **MONO)
    else:
        ax.text(xmin + 2, ymax + 2, "0 N tap", fontsize=8, **MONO)
    ax.set(xlim=(min(xmin, cx, rx) - 12, max(xmax, cx, rx) + 14),
           ylim=(min(ymin, cy, ry) - 10, max(ymax, cy, ry) + 12))
    finish_plot(fig, path)


def main():
    suite = {task: data.copy() for task, data in TASKS.items()}
    for task, refs in REFERENCES.items():
        suite[task]["references"] = {}
        folder = OUT / "suite" / task
        folder.mkdir(parents=True, exist_ok=True)
        for name, design in refs.items():
            result, fields = evaluate(task, design)
            result["design"] = design
            artifacts = {}
            title = f"{task.replace('_', ' ').title()} / {name}"
            for case, field in zip(result["cases"], fields):
                if task == "phone_stand" and "support_mm" in case:
                    tag = "support" if case["id"] == "nominal" else case["id"]
                    path = folder / f"{name}_{tag}.png"
                    plot_stand(case, path, title)
                elif field is not None:
                    path = folder / f"{name}_{case['id']}.png"
                    plot_stress(task, field, case, path, title)
                else:
                    continue
                artifacts[case["id"]] = path.relative_to(OUT).as_posix()
            path = folder / f"{name}.json"
            path.write_text(json.dumps(result, indent=2) + "\n")
            suite[task]["references"][name] = {"result": path.relative_to(OUT).as_posix(),
                                                "artifacts": artifacts}
            print(f"{task} {name}: {result['survival']:.1%} survival, nominal {'pass' if result['nominal_pass'] else 'FAIL'}")
    suite["shelf_bracket"]["references"] = {
        name: {"result": f"reference/{name}.json",
               "artifacts": {case["id"]: f"reference/{name}_fem_{case['id']}.png" for case in CASES if case["mult"]}}
        for name in ("robust", "fragile")
    }
    counts = {"tasks": len(suite), "load_cases": sum(len(task["cases"]) for task in suite.values()),
              "held_out_cases": sum(len(task["cases"]) - 1 for task in suite.values()),
              "rules": len({rule for task in suite.values() for rule in task["rules"]}),
              "references": sum(len(task["references"]) for task in suite.values())}
    (OUT / "suite.json").write_text(json.dumps({"counts": counts, "tasks": suite}, indent=2) + "\n")
    print(counts)


if __name__ == "__main__":
    main()
