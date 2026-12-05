"""Offline physics fixtures. Lengths in mm, forces in N, stresses in MPa."""
import math

import numpy as np

from . import fem
from .checker import (
    LAYER_KNOCKDOWN, MIN_FEATURE, MIN_SF, PLA_DENSITY, PLA_E, PLA_YIELD,
    clean_profile, cut, min_feature, polygon_area, validate,
)
from .quality import sharp_notches, unsupported_overhangs, web_thickness

THERMAL = {20: 1.0, 40: 0.6, 60: 0.25}
ENDURANCE = 0.3


def load(name, force, **conditions):
    return {"id": name, "force_n": force, **conditions}


TASKS = {
    "wall_hook": {
        "brief": "Design an extruded PLA wall hook for a 25 N hanging load on the saddle 60 mm from the wall. Keep a retaining lip beyond it.",
        "rules": ["strength", "deflection", "anchor_pullout", "thermal_derating", "layer_knockdown",
                  "fatigue", "minimum_feature", "sharp_notch"],
        "cases": [load("nominal", 25), load("heavy_bag", 110), load("peel", 25, outward_n=75),
                  load("warm40", 60, temp_c=40), load("hot60", 60, temp_c=60),
                  load("repeated", 95, cyclic=True), load("cross_layer", 65, across=True)],
    },
    "phone_stand": {
        "brief": "Design a desktop PLA stand to cradle a 200 g, 150 mm phone at 65° above the desk. Assume the bottom of the phone sits at (15, 8) mm in the side view.",
        "rules": ["support_polygon", "tap_tipping", "unsupported_overhang"],
        "cases": [load("nominal", 0), load("light_tap", 0.18), load("hard_tap", 0.55),
                  load("off_center", 0.12, side_n=0.35, phone_offset_mm=12),
                  load("reverse_tap", -0.22)],
    },
    "truss_bridge": {
        "brief": "Design a pin-jointed planar PLA truss with a continuous deck spanning 200 mm between two supports and carrying 30 N at the center deck node.",
        "rules": ["strength", "deflection", "euler_buckling", "thermal_derating", "layer_knockdown", "fatigue"],
        "cases": [load("nominal", 30), load("cargo", 90), load("heavy_cargo", 160),
                  load("warm40", 90, temp_c=40), load("hot60", 60, temp_c=60),
                  load("repeated", 120, cyclic=True), load("cross_layer", 110, across=True)],
    },
}


def material(case):
    """Apply the temperature factor to E and yield and the layer factor to yield only."""
    factor = THERMAL[case.get("temp_c", 20)]
    return PLA_E * factor, PLA_YIELD * factor * (LAYER_KNOCKDOWN if case.get("across") else 1.0)


def fatigue_pass(peak_stress, yield_stress):
    """Fully reversed cycling (±peak): stress amplitude equals peak."""
    return peak_stress <= ENDURANCE * yield_stress


def strength_checks(stress, displacement, limit, sy, case):
    checks = {"strength": stress <= sy / MIN_SF, "deflection": displacement <= limit}
    if case.get("cyclic"):
        checks["fatigue"] = fatigue_pass(stress, sy)
    return checks


def euler_load(E, inertia, length, end_factor=1):
    return math.pi ** 2 * E * inertia / (end_factor * length) ** 2


def anchor_tension(downward, outward, arm, spacing):
    """Conservative top-anchor reaction: assign all direct pull plus moment / screw spacing."""
    return outward + downward * arm / spacing


def hook(profile, width, case):
    profile = clean_profile(profile)
    if validate(profile, width):
        raise ValueError("invalid hook profile")
    mount = cut(profile, 0, 0.25)
    if len(mount) != 1 or mount[0][1] - mount[0][0] <= 10:
        raise ValueError("need one wall pad with two anchors, each 5 mm from its nearest edge")
    spacing = mount[0][1] - mount[0][0] - 10
    E, sy = material(case)
    F = case["force_n"]
    r = fem.solve(profile, width, E, F=F, h=2, shelf_depth=60, contact_z=0)
    # [N] hardware rating from the benchmark fixture, not a property of the PLA part.
    pull = anchor_tension(F, case.get("outward_n", 0), 60, spacing)
    stress, delta = r["peak_vm"], r["tip_deflection"]
    checks = strength_checks(stress, delta, 1.5, sy, case)
    checks["anchor_pullout"] = pull <= 400 / MIN_SF
    web, notches = web_thickness(profile, width), sharp_notches(profile)
    checks["minimum_feature"] = web >= MIN_FEATURE
    checks["sharp_notch"] = not notches
    return {"peak_mpa": stress, "allowable_mpa": sy / MIN_SF, "deflection_mm": delta,
            "anchor_tension_n": pull, "min_feature_mm": web, "sharp_notches": notches, "checks": checks}, r


def profile_com_x(profile):
    """Polygon centroid Cx = sum((xi + xj)(xi zj − xj zi))/(6A)."""
    pairs = list(zip(profile, profile[1:] + profile[:1]))
    return sum((a[0] + b[0]) * (a[0] * b[1] - b[0] * a[1]) for a, b in pairs) / (6 * polygon_area(profile))


def stability_margin(x, y, support):
    """Signed distance to the closest boundary of a rectangular support polygon."""
    xmin, xmax, ymin, ymax = support
    return min(x - xmin, xmax - x, y - ymin, ymax - y)


def phone_stand(profile, width, case):
    profile = clean_profile(profile)
    if validate(profile, width):
        raise ValueError("invalid stand profile")
    if not any(lo <= 8 <= hi + 1e-6 for lo, hi in cut(profile, 0, 15)):
        raise ValueError("the benchmark phone seat does not touch the stand")
    floor = min(z for _, z in profile)
    toes = [x for x, z in profile if abs(z - floor) <= 1e-6]
    if len(toes) < 2 or min(toes) == max(toes):
        raise ValueError("no support footprint")
    support = [min(toes), max(toes), -width / 2, width / 2]
    body_kg = polygon_area(profile) * width * PLA_DENSITY / 1000
    phone_kg = 0.2
    lean = math.radians(65)
    px = 15 + 75 * math.cos(lean)
    height = 8 + 150 * math.sin(lean) - floor
    m = body_kg + phone_kg
    cx = (body_kg * profile_com_x(profile) + phone_kg * px) / m
    cy = phone_kg * case.get("phone_offset_mm", 0) / m
    # No sliding: the force times its height shifts the required floor reaction by Fh/W.
    rx = cx + case["force_n"] * height / (9.81 * m)
    ry = cy + case.get("side_n", 0) * height / (9.81 * m)
    rest, tapped = stability_margin(cx, cy, support), stability_margin(rx, ry, support)
    overhangs = unsupported_overhangs(profile)
    return {"com_mm": [cx, cy], "reaction_mm": [rx, ry], "support_mm": support,
            "rest_margin_mm": rest, "tap_margin_mm": tapped,
            "unsupported_overhangs": overhangs,
            "checks": {"support_polygon": rest > 0, "tap_tipping": tapped > 0,
                       "unsupported_overhang": not overhangs}}, None


def truss_bridge(nodes, members, case):
    """Axial truss FEM: K_e = EA/L bᵀb, b = [-cx,-cz,cx,cz]; N_e = (EA/L) b u_e."""
    xy = np.asarray(nodes, float)
    left, middle, right = (list(map(tuple, nodes)).index((x, 0)) for x in (0, 100, 200))
    E, sy = material(case)
    K = np.zeros((2 * len(xy), 2 * len(xy)))
    elements, sizes = [], []
    for i, j, width, depth in members:
        direction = xy[j] - xy[i]
        length = float(np.linalg.norm(direction))
        if not length or min(width, depth) < MIN_FEATURE:
            raise ValueError("invalid strut length or cross-section")
        b = np.r_[-direction, direction] / length
        ids = [2 * i, 2 * i + 1, 2 * j, 2 * j + 1]
        area = width * depth
        stiffness = E * area / length
        inertia = area * min(width, depth) ** 2 / 12
        K[np.ix_(ids, ids)] += stiffness * np.outer(b, b)
        elements.append((ids, b, stiffness, area, euler_load(E, inertia, length)))
        sizes.append([i, j])
    free = np.setdiff1d(np.arange(len(K)), [2 * left, 2 * left + 1, 2 * right + 1])
    f, u = np.zeros(len(K)), np.zeros(len(K))
    f[2 * middle + 1] = -case["force_n"]
    reduced = K[np.ix_(free, free)]
    if np.linalg.matrix_rank(reduced) != len(free):
        raise ValueError("truss is an unrestrained mechanism")
    u[free] = np.linalg.solve(reduced, f[free])
    axial = [float(k * (b @ u[ids])) for ids, b, k, _, _ in elements]
    stress = np.array([abs(force) / elem[3] for force, elem in zip(axial, elements)])
    compression_sf = [elem[4] / -force for force, elem in zip(axial, elements) if force < -1e-9]
    buckle_sf = min(compression_sf, default=math.inf)
    delta = float(-u[2 * middle + 1])
    checks = strength_checks(float(stress.max()), delta, 200 / 250, sy, case)
    checks["euler_buckling"] = buckle_sf >= MIN_SF
    return {"peak_mpa": float(stress.max()), "allowable_mpa": sy / MIN_SF,
            "deflection_mm": delta, "buckling_sf": buckle_sf if math.isfinite(buckle_sf) else None,
            "checks": checks}, {"xy": xy, "members": sizes, "stress": stress}


ANALYZERS = {"wall_hook": hook, "phone_stand": phone_stand, "truss_bridge": truss_bridge}


def evaluate(task, design):
    cases = []
    fields = []
    for case in TASKS[task]["cases"]:
        try:
            result, field = ANALYZERS[task](*design, case)
            cases.append({**case, **result, "pass": all(result["checks"].values())})
        except (ValueError, np.linalg.LinAlgError) as exc:
            field = None
            cases.append({**case, "pass": False, "error": str(exc), "checks": {}})
        fields.append(field)
    unseen = cases[1:]
    return {"cases": cases, "nominal_pass": cases[0]["pass"],
            "survival": sum(c["pass"] for c in unseen) / len(unseen)}, fields
