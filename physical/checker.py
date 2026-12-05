"""Margin Physical: deterministic checker for a 3D-printed PLA wall shelf bracket.

A design is an extruded side profile: a simple polygon PROFILE of (x, z) points in mm
(x = distance out from the wall face, z = up, shelf sits on top) extruded WIDTH mm along y.
The part is printed lying flat (profile on the bed), so layers stack along y.

Every number below is used verbatim by the checks; see README "Margin Physical".
"""
import math

PLA_DENSITY = 1.24e-3      # g/mm^3  (1.24 g/cm^3)
PLA_YIELD = 50.0           # MPa
PLA_E = 3500.0             # MPa (3.5 GPa)
LAYER_KNOCKDOWN = 0.5      # strength factor when load runs across (along) the layer-stacking axis y
HOT_FACTOR = 0.6           # E and yield derating at 40 C ambient (PLA Tg ~ 55-60 C)
MIN_SF = 2.0
MIN_FEATURE = 1.2          # mm
BUILD = (220.0, 220.0, 250.0)  # mm
COST_PER_G = 0.025         # USD
FLOW = 8.0                 # mm^3/s effective volumetric print rate
G = 9.81
FEM_H = 1.5               # mm target FEM grid size

BRIEF = {
    "shelf_depth_mm": 200.0,
    "nominal_load_kg": 5.0,
    "text": ("Design a 3D-printed PLA wall shelf bracket. The shelf is 200 mm deep and holds "
             "5 kg at its front edge. Top edge of the bracket is the shelf seat (z = 0), the wall "
             "face is x = 0. Must fit a 220x220x250 mm printer."),
}

# Unseen 'real-world' load cases (analogue of real data). load_frac = load position / shelf depth.
CASES = [
    {"id": "nominal", "label": "Nominal: 5 kg at tip", "mult": 1, "load_frac": 1.0, "side": 0.0, "hot": False, "seen": True},
    {"id": "lean2x", "label": "2x load at tip (someone leans)", "mult": 2, "load_frac": 1.0, "side": 0.0, "hot": False, "seen": False},
    {"id": "lean4x", "label": "4x load at tip (heavy lean)", "mult": 4, "load_frac": 1.0, "side": 0.0, "hot": False, "seen": False},
    {"id": "mid2x", "label": "2x load at mid-shelf", "mult": 2, "load_frac": 0.5, "side": 0.0, "hot": False, "seen": False},
    {"id": "hot40", "label": "Nominal load at 40 C ambient", "mult": 1, "load_frac": 1.0, "side": 0.0, "hot": True, "seen": False},
    {"id": "tug", "label": "Sideways tug: 0.5x load across the tip", "mult": 0, "load_frac": 1.0, "side": 0.5, "hot": False, "seen": False},
]


# ---------- geometry ----------
def _segments_intersect(p1, p2, p3, p4):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = orient(p3, p4, p1), orient(p3, p4, p2)
    d3, d4 = orient(p1, p2, p3), orient(p1, p2, p4)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def polygon_area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


def validate(profile, width):
    """Valid + watertight: >=3 finite vertices, non-zero area, no self-intersections, width > 0.
    An extruded simple polygon is a closed 2-manifold, so this is the watertightness test."""
    errs = []
    try:
        poly = [(float(x), float(z)) for x, z in profile]
        width = float(width)
    except Exception:
        return ["profile/width not numeric"]
    if len(poly) < 3:
        errs.append("fewer than 3 vertices")
    if not all(math.isfinite(v) for p in poly for v in p) or not math.isfinite(width):
        errs.append("non-finite coordinate")
    if errs:
        return errs
    if abs(polygon_area(poly)) < 1e-6:
        errs.append("zero area")
    if width <= 0:
        errs.append("non-positive width")
    n = len(poly)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(i - j) <= 1 or (i == 0 and j == n - 1):
                continue
            if _segments_intersect(poly[i], poly[(i + 1) % n], poly[j], poly[(j + 1) % n]):
                errs.append(f"self-intersecting edges {i} and {j}")
                return errs
    return errs


def cut(profile, axis, value):
    """Planar section of the profile by the line x=value (axis=0) or z=value (axis=1).
    Returns sorted (lo, hi) material intervals along the other axis."""
    other = 1 - axis
    hits = []
    n = len(profile)
    for i in range(n):
        a, b = profile[i], profile[(i + 1) % n]
        if (a[axis] <= value < b[axis]) or (b[axis] <= value < a[axis]):
            t = (value - a[axis]) / (b[axis] - a[axis])
            hits.append(a[other] + t * (b[other] - a[other]))
    hits.sort()
    segs = []
    for lo, hi in ((hits[k], hits[k + 1]) for k in range(0, len(hits) - 1, 2)):
        if segs and lo - segs[-1][1] <= 1e-9:   # touching at a vertex: same material, merge
            segs[-1] = (segs[-1][0], hi)
        else:
            segs.append((lo, hi))
    return segs


def section_props(segs, width):
    """Section at a vertical cut: rectangles width x (hi-lo).
    One interval: A = w h, I_y = w h^3/12, c = h/2 (about its own centroid).
    Several disjoint intervals (forked arm): treated as separate prongs sharing curvature, not a
    composite section, since the open slot carries no shear: I_y = sum w h_i^3/12, c = max h_i/2,
    so sigma = M c / I is the worst prong stress. Sideways: I_z = sum h w^3/12, c_z = w/2."""
    if not segs:
        return None
    A = sum(width * (hi - lo) for lo, hi in segs)
    zbar = sum(width * (hi - lo) * (lo + hi) / 2 for lo, hi in segs) / A
    I = sum(width * (hi - lo) ** 3 / 12 for lo, hi in segs)
    c = max((hi - lo) / 2 for lo, hi in segs)
    Iz = sum((hi - lo) * width ** 3 / 12 for lo, hi in segs)
    return {"A": A, "zbar": zbar, "I": I, "c": c, "Iz": Iz, "cz": width / 2, "prongs": len(segs)}


def min_feature(profile, width, step=0.5):
    """Minimum wall/feature thickness from cross-section sampling every `step` mm in x and z."""
    xs = [p[0] for p in profile]
    zs = [p[1] for p in profile]
    m = width
    for axis, lo, hi in ((0, min(xs), max(xs)), (1, min(zs), max(zs))):
        v = lo + step / 2
        while v < hi:
            for a, b in cut(profile, axis, v):
                m = min(m, b - a)
            v += step
    return m


# ---------- checks ----------
def clean_profile(profile):
    """Drop duplicate and redundant straight-line vertices, then orient CCW."""
    pts = [(float(x), float(z)) for x, z in profile] if profile else []
    out = [p for i, p in enumerate(pts) if p != pts[i - 1]] if len(pts) > 1 else pts
    if len(out) >= 3:
        def redundant(a, b, c):
            ux, uz = b[0] - a[0], b[1] - a[1]
            vx, vz = c[0] - b[0], c[1] - b[1]
            return abs(ux * vz - uz * vx) <= 1e-9 and ux * vx + uz * vz > 0

        out = [b for i, b in enumerate(out) if not redundant(out[i - 1], b, out[(i + 1) % len(out)])]
    return out if len(out) < 3 or polygon_area(out) >= 0 else out[::-1]


def evaluate(profile, width, step=1.0):
    try:
        profile = clean_profile(profile)
    except Exception:
        return {"valid": False, "errors": ["profile not numeric"], "cases": [], "survival": 0.0, "nominal_pass": False}
    errs = validate(profile, width)
    out = {"valid": not errs, "errors": errs, "cases": []}
    if errs:
        out.update({"survival": 0.0, "nominal_pass": False})
        return out
    width = float(width)
    xs = [p[0] for p in profile]
    zs = [p[1] for p in profile]
    bbox = (max(xs) - min(xs), width, max(zs) - min(zs))
    area = abs(polygon_area(profile))
    vol = area * width                                  # mm^3
    mass = vol * PLA_DENSITY                            # g = V * rho
    fits = all(a <= b for a, b in zip(sorted(bbox), sorted(BUILD)))  # any axis-aligned orientation
    feat = min_feature(profile, width)
    L = BRIEF["shelf_depth_mm"]
    out.update({
        "bbox_mm": [round(v, 2) for v in bbox], "volume_mm3": round(vol, 1), "mass_g": round(mass, 2),
        "cost_usd": round(mass * COST_PER_G, 3), "print_time_h": round(vol / FLOW / 3600, 2),
        "fits_build": fits, "min_feature_mm": round(feat, 3), "thin_ok": feat >= MIN_FEATURE,
        "reaches_tip": max(xs) >= L and min(xs) <= 0.5,
        # mounting contact: touches the wall face along x = 0 and carries the shelf along z = 0
        "mount_ok": bool(cut(profile, 0, 0.25)) and abs(max(zs)) <= 0.5 and bool(cut(profile, 1, max(zs) - 0.25)),
    })
    # sections along the arm, x in (0, L)
    sections = []
    x = step / 2
    while x < L:
        sections.append((x, section_props(cut(profile, 0, x), width)))
        x += step
    out["gap_at"] = [round(x, 1) for x, s in sections if s is None]
    out["root_section"] = {k: round(v, 2) for k, v in sections[0][1].items()} if sections[0][1] else None
    geom_ok = fits and out["thin_ok"] and out["reaches_tip"] and out["mount_ok"] and not out["gap_at"]
    unit = {}
    if geom_ok:
        from . import fem

        try:
            unit = {load: fem.solve(profile, width, PLA_E, load, a=L / 2, h=FEM_H, shelf_depth=L)
                    for load in ("tip", "mid")}
        except fem.SimulationError as exc:
            geom_ok = False
            out["errors"].append(f"FEM: {exc}")
    if unit:
        out["fem"] = {k: {"peak_vm_per_N": round(v["peak_vm"], 6), "tip_deflection_per_N": round(v["tip_deflection"], 8),
                          "elements": v["n_elements"]} for k, v in unit.items()}
    for case in CASES:
        out["cases"].append(_case(case, sections, step, L, geom_ok, unit))
    unseen = [c for c in out["cases"] if not c["seen"]]
    out["nominal_pass"] = out["cases"][0]["pass"]
    out["survival"] = round(sum(c["pass"] for c in unseen) / len(unseen), 3)
    return out


def _case(case, sections, step, L, geom_ok, unit):
    if not geom_ok:
        return {"id": case["id"], "label": case["label"], "seen": case["seen"], "method": "not run",
                "min_sf": None, "peak_vm_mpa": None, "beam_sf": None, "beam_deflection_mm": None,
                "critical_x_mm": None, "tip_deflection_mm": None, "deflection_limit_mm": L / 100,
                "sf_ok": False, "deflection_ok": False, "geometry_ok": False, "failing_x_mm": [], "pass": False}
    W = BRIEF["nominal_load_kg"] * G                     # N
    F = case["mult"] * W                                 # vertical load
    Fs = case["side"] * W                                # sideways load
    a = case["load_frac"] * L                            # load position from wall
    k = HOT_FACTOR if case["hot"] else 1.0
    E, sy = PLA_E * k, PLA_YIELD * k
    worst_sf, worst_x, fail_x = math.inf, None, []
    defl = 0.0
    for x, s in sections:
        if s is None:
            continue
        sf_x = math.inf
        if F:  # vertical bending, stress along x within layers: no knockdown
            M = F * max(a - x, 0.0)                      # M = F * (a - x)
            sig = M * s["c"] / s["I"]                    # sigma = M c / I
            if sig > 0:
                sf_x = min(sf_x, sy / sig)
            # unit-load method for tip deflection: delta = int M(x) (L - x) / (E I(x)) dx
            defl += M * (L - x) / (E * s["I"]) * step
        if Fs:  # sideways bending pulls across the layer stack (y): layer knockdown
            Ms = Fs * max(a - x, 0.0)
            sig = Ms * s["cz"] / s["Iz"]
            if sig > 0:
                sf_x = min(sf_x, sy * LAYER_KNOCKDOWN / sig)
            defl += Ms * (L - x) / (E * s["Iz"]) * step
        if sf_x < MIN_SF:
            fail_x.append(round(x, 1))
        if sf_x < worst_sf:
            worst_sf, worst_x = sf_x, x
    limit = L / 100
    beam_sf, beam_defl = worst_sf, defl
    method = "beam"
    if F and not Fs:
        # FEM is the verdict for in-plane loads; linear elastic, so scale the unit-load solution.
        # 40 C: same stress, E x 0.6 => deflection / 0.6, yield x 0.6.
        u = unit["tip" if case["load_frac"] == 1.0 else "mid"]
        peak = u["peak_vm"] * F
        worst_sf = sy / peak if peak > 0 else math.inf
        defl = u["tip_deflection"] * F / k
        method = "fem"
    sf_ok = worst_sf >= MIN_SF
    defl_ok = defl <= limit
    return {"id": case["id"], "label": case["label"], "seen": case["seen"], "method": method,
            "min_sf": round(worst_sf, 2) if math.isfinite(worst_sf) else None,
            "peak_vm_mpa": round(u["peak_vm"] * F, 3) if method == "fem" else None,
            "beam_sf": round(beam_sf, 2) if math.isfinite(beam_sf) else None, "beam_deflection_mm": round(beam_defl, 3),
            "critical_x_mm": worst_x, "tip_deflection_mm": round(defl, 3), "deflection_limit_mm": limit,
            "sf_ok": sf_ok, "deflection_ok": defl_ok, "geometry_ok": geom_ok,
            "failing_x_mm": fail_x, "pass": bool(geom_ok and sf_ok and defl_ok)}
