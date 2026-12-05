"""Regenerate suite manifests, reference measurements and case heatmaps."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import ListedColormap, Normalize
from matplotlib.patches import Rectangle
import numpy as np

from .checker import BRIEF, CASES
from .designs.suite_refs import REFERENCES
from .suite import TASKS, evaluate

OUT = Path(__file__).resolve().parents[1] / "results" / "physical"
SHELF = {"brief": BRIEF["text"], "cases": CASES,
         "rules": ["valid_watertight", "build_volume", "minimum_feature", "shelf_contact",
                   "strength", "deflection", "thermal_derating", "layer_knockdown"]}


def plot_stress(task, field, case, path, title):
    fig, ax = plt.subplots(figsize=(5.8, 2.8), dpi=110)
    allow = case["allowable_mpa"]
    norm = Normalize(0, allow)
    xy = field["xy"]
    if task == "wall_hook":
        tris, vm = field["tris"], field["vm"]
        plot = ax.tripcolor(*xy.T, tris, facecolors=np.minimum(vm, allow), cmap="viridis", norm=norm)
        over = vm > allow
        if over.any():
            ax.tripcolor(*xy.T, tris[over], facecolors=np.ones(over.sum()), cmap=ListedColormap(["#d0402b"]))
    else:
        vm = field["stress"]
        plot = LineCollection(xy[field["members"]], cmap="viridis", norm=norm, linewidths=4)
        plot.set_array(vm)
        ax.add_collection(plot)
        for ids, over in zip(field["members"], vm > allow):
            if over:
                ax.plot(*xy[ids].T, color="#d0402b", linewidth=4)
        ax.autoscale()
    ax.set_aspect("equal")
    ax.set(xlabel="x (mm)", ylabel="z (mm)",
           title=f"{title}: {case['id']} · {case['peak_mpa']:.2f} MPa")
    fig.colorbar(plot, ax=ax, label="Stress (MPa); red > allowable")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_stand(result, path, title):
    fig, ax = plt.subplots(figsize=(5.8, 2.8), dpi=110)
    xmin, xmax, ymin, ymax = result["cases"][0]["support_mm"]
    ax.add_patch(Rectangle((xmin, ymin), xmax - xmin, ymax - ymin, fc="#e8f1ec", ec="#2f6b4f"))
    for case in result["cases"]:
        x, y = case["reaction_mm"]
        ax.scatter(x, y, color="#2f6b4f" if case["pass"] else "#d0402b", zorder=2)
        ax.annotate(case["id"], (x, y), xytext=(0, 6 if case["id"] != "light_tap" else -12),
                    textcoords="offset points", fontsize=7, ha="center")
    ax.autoscale()
    ax.margins(0.12)
    ax.set(xlabel="x (mm)", ylabel="y (mm)", title=f"{title}: required floor reaction")
    ax.set_aspect("equal")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    suite = {"shelf_bracket": SHELF.copy(), **{task: data.copy() for task, data in TASKS.items()}}
    for task, refs in REFERENCES.items():
        suite[task]["references"] = {}
        folder = OUT / "suite" / task
        folder.mkdir(parents=True, exist_ok=True)
        for name, design in refs.items():
            result, fields = evaluate(task, design)
            result["design"] = design
            artifacts = {}
            title = f"{task.replace('_', ' ').title()} / {name}"
            if task == "phone_stand":
                path = folder / f"{name}_support.png"
                plot_stand(result, path, title)
                artifacts["support"] = path.relative_to(OUT).as_posix()
            else:
                for case, field in zip(result["cases"], fields):
                    if field is None:
                        continue
                    path = folder / f"{name}_{case['id']}.png"
                    plot_stress(task, field, case, path, title)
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
