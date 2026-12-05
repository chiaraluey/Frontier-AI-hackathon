"""STL export and matplotlib render of an extruded-profile bracket; failing sections drawn red."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from .checker import polygon_area, cut, clean_profile, BRIEF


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


def render_fem(profile, width, case, path, title=""):
    """Von Mises heatmap with an explicit allowable-stress overlay and scored peak."""
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import Rectangle
    from . import fem
    from .checker import BRIEF as B, G, PLA_E, PLA_YIELD, HOT_FACTOR, MIN_SF, FEM_H
    profile = clean_profile(profile)
    L = B["shelf_depth_mm"]
    k = HOT_FACTOR if case["hot"] else 1.0
    F = case["mult"] * B["nominal_load_kg"] * G
    r = fem.solve(profile, width, PLA_E * k, "tip" if case["load_frac"] == 1.0 else "mid",
                  a=case["load_frac"] * L, F=F, h=FEM_H, shelf_depth=L)
    allow = PLA_YIELD * k / MIN_SF
    xy, tris, vm = r["xy"], r["tris"], r["vm"]
    peak_idx = np.argmax(np.where(r["away"], vm, -np.inf))
    peak = vm[peak_idx]
    sf = PLA_YIELD * k / peak
    passed = sf >= MIN_SF and r["tip_deflection"] <= L / 100
    cream, ink, mute, red = "#fbf9f4", "#25211d", "#655b50", "#d23c2c"
    mono = {"fontfamily": "monospace", "color": ink}
    palette = LinearSegmentedColormap.from_list("cream_amber", ["#eeeae2", "#f4d6a1", "#d58b25"])
    fig, ax = plt.subplots(figsize=(10, 5), dpi=160, facecolor=cream)
    fig.subplots_adjust(left=0.075, right=0.88, bottom=0.18, top=0.80)
    ax.set_facecolor(cream)
    tpc = ax.tripcolor(*xy.T, tris, facecolors=np.minimum(vm, allow), cmap=palette, vmin=0, vmax=allow,
                       edgecolors="none")
    over = vm > allow
    if over.any():
        ax.add_collection(PolyCollection(xy[tris[over]], facecolors=red, edgecolors="none", antialiased=False))
    xmin, zmin = xy.min(axis=0)
    xmax, zmax = xy.max(axis=0)
    wall = xy[np.abs(xy[:, 0] - xmin) <= fem.TOL, 1]
    ax.add_patch(Rectangle((xmin - 7, min(wall)), 7, max(wall) - min(wall),
                           facecolor="#e5e0d7", edgecolor=mute, linewidth=0.8, hatch="////"))
    load_x = case["load_frac"] * L
    ax.annotate(f"{F:.1f} N", (load_x, zmax), (load_x, zmax + 27),
                ha="center", va="bottom", fontsize=10, **mono,
                arrowprops={"arrowstyle": "-|>", "color": ink, "lw": 1.4, "shrinkB": 0})
    peak_x, peak_z = xy[tris[peak_idx]].mean(axis=0)
    ax.scatter(peak_x, peak_z, s=32, facecolor=cream, edgecolor=ink, linewidth=1.2, zorder=4)
    right = peak_x > (xmin + xmax) / 2
    ax.annotate(f"peak {peak:.1f} MPa, SF {sf:.2f}", (peak_x, peak_z),
                (-18 if right else 18, -21 if peak_z >= zmax - 10 else 14), textcoords="offset points",
                ha="right" if right else "left", va="center", fontsize=8, **mono, zorder=5,
                bbox={"boxstyle": "round,pad=.25", "fc": cream, "ec": "#c9bdac"},
                arrowprops={"arrowstyle": "-", "color": ink, "lw": 0.7})
    cbar = fig.colorbar(tpc, ax=ax, fraction=0.035, pad=0.025)
    cbar.set_label("von Mises stress (MPa)", fontsize=8, **mono)
    cbar.outline.set_edgecolor("#c9bdac")
    for axis in (ax, cbar.ax):
        axis.tick_params(colors=mute, labelsize=8)
        for tick in axis.get_xticklabels() + axis.get_yticklabels():
            tick.set_fontfamily("monospace")
    ax.spines[["top", "right"]].set_visible(False)
    for side in ("bottom", "left"):
        ax.spines[side].set_color("#c9bdac")
    ax.set(xlim=(xmin - 12, xmax + 19), ylim=(zmin - 7, zmax + 37), aspect="equal")
    ax.set_xlabel("x (mm)", fontsize=8, **mono)
    ax.set_ylabel("z (mm)", fontsize=8, **mono)
    fig.text(0.075, 0.914, f"{title.upper()}  /  {case['label']}  ·  {'PASS' if passed else 'FAIL'}  ·  SF {sf:.2f}",
             fontsize=12, fontweight="bold", **mono)
    fig.text(0.075, 0.86, f"RED: ABOVE {allow:.1f} MPa  |  TIP DEFLECTION {r['tip_deflection']:.2f} / {L/100:.2f} mm",
             fontsize=8, fontfamily="monospace", color=mute)
    fig.savefig(path, facecolor=cream)
    plt.close(fig)
