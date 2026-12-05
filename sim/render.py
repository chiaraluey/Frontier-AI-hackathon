"""Draw recorded frame endpoints against the world geometry."""
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle

from sim.scenarios import CASES


def render(result, path, name):
    fig, axes = plt.subplots(2, 4, figsize=(13, 6.3), layout="constrained")
    for ax, case, result_case in zip(axes.flat, CASES, result["cases"], strict=True):
        track = result_case["trajectory"]
        pts = [p for p in track if p is not None]
        xs, ys = zip(*pts)
        for x0, y0, x1, y1 in case.solids:
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, color="#cbc9bf"))
        ax.plot(xs, ys, ".-", color="#2f6b75", markersize=3, linewidth=1)
        bad = sorted({n for frames in result_case["failure_frames"].values() for n in frames})
        if bad:
            missed = [track[n] or pts[-1] for n in bad]
            ax.scatter(*zip(*missed), c="#d0402b", s=19, zorder=3)
        xlim = (min(min(xs) - 0.5, -0.5), max(max(xs) + 0.5, 2.5))
        ylim = (min(min(ys) - 0.5, -0.5), max(max(ys) + 0.5, 2))
        ax.set(xlim=xlim, ylim=ylim, xlabel="x (m)", ylabel="y (m)")
        ax.set_title(f"{case.id} · {'pass' if not bad else 'FAIL'}",
                     color="#2f6b4f" if not bad else "#d0402b")
    fig.suptitle(f"Margin Sim — {name[:80]} | red = failed frame; missing state at last known position",
                 fontsize=13)
    fig.savefig(path, dpi=120)
    plt.close(fig)
