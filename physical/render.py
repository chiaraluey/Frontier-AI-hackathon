"""STL export and matplotlib render of an extruded-profile bracket; failing sections drawn red."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np

from .checker import BRIEF, MIN_SF, clean_profile, cut, polygon_area

CREAM, INK, MUTE, RED = "#fbf9f4", "#25211d", "#655b50", "#d23c2c"
MONO = {"fontfamily": "monospace", "color": INK}
PALETTE = LinearSegmentedColormap.from_list("cream_amber", ["#eeeae2", "#f4d6a1", "#d58b25"])


def _ear_clip(poly):
    pts = list(poly) if polygon_area(poly) > 0 else list(reversed(poly))
    idx = list(range(len(pts)))
    tris = []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= 0 and cross(b, c, p) >= 0 and cross(c, a, p) >= 0

    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cross(a, b, c) <= 0:
                continue
            if any(inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((a, b, c))
            idx.pop(k)
            break
    if len(idx) == 3:
        tris.append(tuple(pts[i] for i in idx))
    return tris


def write_stl(profile, width, path, name="bracket"):
    """ASCII STL of the extruded profile (two capped faces + side quads), outward-facing.
    A CCW (x, z) triangle mapped to (x, 0, z) has normal -y, so the y=0 cap keeps its order."""
    profile = clean_profile(profile)
    tris = []
    for a, b, c in _ear_clip(profile):
        tris.append(((a[0], 0, a[1]), (b[0], 0, b[1]), (c[0], 0, c[1])))
        tris.append(((a[0], width, a[1]), (c[0], width, c[1]), (b[0], width, b[1])))
    n = len(profile)
    for i in range(n):
        p, q = profile[i], profile[(i + 1) % n]
        tris.append(((p[0], 0, p[1]), (q[0], width, q[1]), (q[0], 0, q[1])))
        tris.append(((p[0], 0, p[1]), (p[0], width, p[1]), (q[0], width, q[1])))
    with open(path, "w") as f:
        f.write(f"solid {name}\n")
        for t in tris:
            f.write("facet normal 0 0 0\n outer loop\n")
            for v in t:
                f.write(f"  vertex {v[0]:.4f} {v[1]:.4f} {v[2]:.4f}\n")
            f.write(" endloop\nendfacet\n")
        f.write(f"endsolid {name}\n")


def render(profile, width, result, path, title=""):
    profile = clean_profile(profile)
    fail_x = sorted({x for c in result.get("cases", []) for x in c.get("failing_x_mm", [])})
    failed = [c["id"] for c in result.get("cases", []) if not c["pass"]]
    fig = plt.figure(figsize=(10, 4.2), dpi=130)
    ax = fig.add_subplot(1, 2, 1, projection="3d")
    faces, colors = [], []
    for a, b, c in _ear_clip(profile):
        for y in (0, width):
            faces.append([(a[0], y, a[1]), (b[0], y, b[1]), (c[0], y, c[1])])
            colors.append("#c9c4b6")
    n = len(profile)
    for i in range(n):
        p, q = profile[i], profile[(i + 1) % n]
        faces.append([(p[0], 0, p[1]), (q[0], 0, q[1]), (q[0], width, q[1]), (p[0], width, p[1])])
        colors.append("#b3ad9d")
    ax.add_collection3d(Poly3DCollection(faces, facecolors=colors, edgecolors="#17191e", linewidths=0.3))
    for x in fail_x:
        segs = cut(profile, 0, x)
        for lo, hi in segs:
            ax.plot([x, x, x, x, x], [0, width, width, 0, 0], [lo, lo, hi, hi, lo], color="#d0402b", lw=0.6)
    xs = [p[0] for p in profile]; zs = [p[1] for p in profile]
    span = max(max(xs) - min(xs), max(zs) - min(zs), width)
    ax.set_xlim(min(xs), min(xs) + span); ax.set_ylim(-span / 2 + width / 2, span / 2 + width / 2)
    ax.set_zlim(max(zs) - span, max(zs)); ax.set_xlabel("x mm"); ax.set_ylabel("y mm"); ax.set_zlabel("z mm")
    ax.view_init(22, -60)
    ax2 = fig.add_subplot(1, 2, 2)
    ax2.fill([p[0] for p in profile], [p[1] for p in profile], color="#c9c4b6", ec="#17191e", lw=0.8)
    for x in fail_x:
        for lo, hi in cut(profile, 0, x):
            ax2.plot([x, x], [lo, hi], color="#d0402b", lw=1.2)
    ax2.axvline(0, color="#6b6e75", lw=3); ax2.text(2, max(zs) + 4, "wall", fontsize=8, color="#6b6e75")
    ax2.annotate("load", (BRIEF["shelf_depth_mm"], 0), (BRIEF["shelf_depth_mm"] - 25, 18),
                 arrowprops=dict(arrowstyle="->"), fontsize=8)
    ax2.set_aspect("equal"); ax2.set_xlabel("x mm (out from wall)"); ax2.set_ylabel("z mm")
    ax2.set_title("side view: red = section with SF < 2 in some case", fontsize=8)
    fig.suptitle(f"{title}  survival {result.get('survival', 0):.0%}  failed: {', '.join(failed) or 'none'}",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_setup(title, subtitle, *, y_label="z (mm)", colorbar=True):
    fig, ax = plt.subplots(figsize=(10, 5), dpi=160, facecolor=CREAM)
    fig.subplots_adjust(left=0.075, right=0.88 if colorbar else 0.95, bottom=0.18, top=0.80)
    ax.set_facecolor(CREAM)
    ax.spines[["top", "right"]].set_visible(False)
    for side in ("bottom", "left"):
        ax.spines[side].set_color("#c9bdac")
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)", fontsize=8, **MONO)
    ax.set_ylabel(y_label, fontsize=8, **MONO)
    fig.text(0.075, 0.914, title, fontsize=12, fontweight="bold", **MONO)
    fig.text(0.075, 0.86, subtitle, fontsize=8, fontfamily="monospace", color=MUTE)
    return fig, ax


def finish_plot(fig, path):
    for axis in fig.axes:
        axis.tick_params(colors=MUTE, labelsize=8)
        for tick in axis.get_xticklabels() + axis.get_yticklabels():
            tick.set_fontfamily("monospace")
    fig.savefig(path, facecolor=CREAM)
    plt.close(fig)


def stress_scale(fig, ax, plot, label):
    cbar = fig.colorbar(plot, ax=ax, fraction=0.035, pad=0.025)
    cbar.set_label(label, fontsize=8, **MONO)
    cbar.outline.set_edgecolor("#c9bdac")


def hatched_support(ax, lower_left, width, height):
    ax.add_patch(Rectangle(lower_left, width, height, facecolor="#e5e0d7", edgecolor=MUTE,
                           linewidth=0.8, hatch="////"))


def force_arrow(ax, label, head, tail, *, va="bottom"):
    ax.annotate(label, head, tail, ha="center", va=va, fontsize=10, **MONO,
                arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 1.4, "shrinkB": 0})


def peak_marker(ax, point, peak, stress_sf, bounds):
    xmin, xmax, zmax = bounds
    peak_x, peak_z = point
    right = peak_x > (xmin + xmax) / 2
    ax.scatter(peak_x, peak_z, s=32, facecolor=CREAM, edgecolor=INK, linewidth=1.2, zorder=4)
    ax.annotate(f"peak {peak:.1f} MPa, SF {stress_sf:.2f}", (peak_x, peak_z),
                (-18 if right else 18, -21 if peak_z >= zmax - 10 else 14), textcoords="offset points",
                ha="right" if right else "left", va="center", fontsize=8, **MONO, zorder=5,
                bbox={"boxstyle": "round,pad=.25", "fc": CREAM, "ec": "#c9bdac"},
                arrowprops={"arrowstyle": "-", "color": INK, "lw": 0.7})


def plot_cst_case(result, allowable, load_point, force, path, title, subtitle, *, outward=0):
    xy, tris, vm = result["xy"], result["tris"], result["vm"]
    fig, ax = plot_setup(title, subtitle)
    plot = ax.tripcolor(*xy.T, tris, facecolors=np.minimum(vm, allowable), cmap=PALETTE,
                        vmin=0, vmax=allowable, edgecolors="none")
    over = vm > allowable
    if over.any():
        ax.add_collection(PolyCollection(xy[tris[over]], facecolors=RED, edgecolors="none", antialiased=False))
    xmin, zmin = xy.min(axis=0)
    xmax, zmax = xy.max(axis=0)
    wall = xy[np.isclose(xy[:, 0], xmin), 1]
    hatched_support(ax, (xmin - 7, min(wall)), 7, max(wall) - min(wall))
    x, z = load_point
    force_arrow(ax, f"{force:.1f} N", (x, z), (x, zmax + 27))
    if outward:
        force_arrow(ax, f"{outward:.1f} N outward", (x + 18, z + 10), (x, z + 10), va="top")
    idx = np.argmax(np.where(result["away"], vm, -np.inf))
    peak_marker(ax, xy[tris[idx]].mean(axis=0), vm[idx], MIN_SF * allowable / vm[idx], (xmin, xmax, zmax))
    ax.set(xlim=(xmin - 12, xmax + 19), ylim=(zmin - 7, zmax + 37))
    stress_scale(fig, ax, plot, "von Mises stress (MPa)")
    finish_plot(fig, path)


def render_fem(profile, width, case, path, title=""):
    """Von Mises heatmap with an explicit allowable-stress overlay and scored peak."""
    from . import fem
    from .checker import G, PLA_E, PLA_YIELD, HOT_FACTOR, FEM_H
    profile = clean_profile(profile)
    L = BRIEF["shelf_depth_mm"]
    k = HOT_FACTOR if case["hot"] else 1.0
    F = case["mult"] * BRIEF["nominal_load_kg"] * G
    x = case["load_frac"] * L
    r = fem.solve(profile, width, PLA_E * k, "tip" if case["load_frac"] == 1.0 else "mid",
                  a=x, F=F, h=FEM_H, shelf_depth=L)
    allow = PLA_YIELD * k / MIN_SF
    sf = PLA_YIELD * k / r["peak_vm"]
    passed = sf >= MIN_SF and r["tip_deflection"] <= L / 100
    subtitle = f"RED: ABOVE {allow:.1f} MPa  |  TIP DEFLECTION {r['tip_deflection']:.2f} / {L / 100:.2f} mm"
    title = f"{title.upper()}  /  {case['label']}  ·  {'PASS' if passed else 'FAIL'}  ·  SF {sf:.2f}"
    plot_cst_case(r, allow, (x, max(p[1] for p in profile)), F, path, title, subtitle)
