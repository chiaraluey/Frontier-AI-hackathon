"""Paired references for the offline simulation suite."""
import math


def hook(depth, nose_depth, width):
    return ([(0, 0), (68, 0), (68, 8), (76, 8), (76, -nose_depth),
             (8, -depth), (0, -depth)], width)


def stand(base, width):
    # The inclined face starts at the phone seat (15, 8 mm) and leans back at 65°.
    rear = 15 + 72 / math.tan(math.radians(65))
    return ([(0, 0), (base, 0), (base, 8), (rear + 8, 80), (rear, 80), (15, 8),
             (10, 8), (10, 18), (5, 18), (5, 8), (0, 8)], width)


def bridge(width, depth):
    nodes = [(0, 0), (100, 0), (200, 0), (50, 40), (150, 40)]
    members = [(0, 1), (1, 2), (0, 3), (3, 1), (1, 4), (4, 2), (3, 4)]
    return nodes, [(i, j, width, depth) for i, j in members]


REFERENCES = {
    "wall_hook": {"robust": hook(52, 20, 16), "fragile": hook(26, 10, 8)},
    "phone_stand": {"robust": stand(113, 90), "fragile": stand(52, 35)},
    "truss_bridge": {"robust": bridge(14, 14), "fragile": bridge(5.5, 6)},
}
