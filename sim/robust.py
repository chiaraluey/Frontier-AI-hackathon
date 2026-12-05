"""Small integration steps with a swept face test on each axis."""
import math


def sweep(x, y, target, boxes, axis):
    hit = False
    for rect in boxes:
        low, other_low, high, other_high = rect if axis == 0 else (rect[1], rect[0], rect[3], rect[2])
        if other_low + 1e-9 < y < other_high - 1e-9:
            if x <= low and target >= low:
                target, hit = low, True
            elif x >= high and target <= high:
                target, hit = high, True
    return target, hit


def step(state, inputs, dt, world):
    x, y = state["x"], state["y"]
    vy, grounded = state["vy"], state["grounded"]
    half = world["half"]
    boxes = [(x0 - half, y0 - half, x1 + half, y1 + half) for x0, y0, x1, y1 in world["solids"]]
    if grounded and inputs["jump"]:
        vy = world["jump_speed"]
    n = max(1, math.ceil(dt * 240))
    h = dt / n
    g = world["gravity"]
    for _ in range(n):
        vx = inputs["vx"]
        x, hit_x = sweep(x, y, x + vx * h, boxes, 0)
        if hit_x:
            vx = 0.0
        dy = (vy - 0.5 * g * h) * h
        y, hit_y = sweep(y, x, y + dy, boxes, 1)
        grounded = hit_y and dy < 0
        vy = 0.0 if hit_y else vy - g * h
    return dict(x=x, y=y, vx=vx, vy=vy, grounded=grounded)
