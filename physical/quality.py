"""Conservative geometric print checks for extruded side profiles."""
import math

from .checker import clean_profile, min_feature


def web_thickness(profile, width):
    return min_feature(clean_profile(profile), width, step=0.25)


def sharp_notches(profile, opening_limit=60):
    """Find reentrant vertices with a void opening of at most opening_limit degrees."""
    points = clean_profile(profile)
    notches = []
    for i, (x, z) in enumerate(points):
        before, after = points[i - 1], points[(i + 1) % len(points)]
        ux, uz = x - before[0], z - before[1]
        vx, vz = after[0] - x, after[1] - z
        turn = math.degrees(math.atan2(ux * vz - uz * vx, ux * vx + uz * vz))
        if turn <= opening_limit - 180 + 1e-8:
            notches.append((x, z))
    return notches


def unsupported_overhangs(profile, limit=45):
    """Down-facing sides printed upright; angle from vertical, excluding the bed."""
    points = clean_profile(profile)
    floor = min(z for _, z in points)
    overhangs = []
    for a, b in zip(points, points[1:] + points[:1]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        if dx <= 0 or (a[1] == floor and b[1] == floor):
            continue
        angle = math.degrees(math.atan2(dx, abs(dz)))
        if angle > limit + 1e-8:
            overhangs.append((a, b, angle))
    return overhangs
