"""One position update per axis, followed by a discrete overlap test."""


def step(state, inputs, dt, world):
    x, y = state["x"], state["y"]
    vx, vy = inputs["vx"], state["vy"]
    half = world["half"]
    if state["grounded"] and inputs["jump"]:
        vy = world["jump_speed"]
    dy = (vy - 0.5 * world["gravity"] * dt) * dt
    vy -= world["gravity"] * dt
    x += vx * dt
    for x0, y0, x1, y1 in world["solids"]:
        if x0 - half < x < x1 + half and y0 - half < y < y1 + half:
            x, vx = (x0 - half if vx > 0 else x1 + half), 0.0
    y += dy
    grounded = False
    for x0, y0, x1, y1 in world["solids"]:
        if x0 - half < x < x1 + half and y0 - half < y < y1 + half:
            grounded = dy < 0
            y, vy = (y1 + half if grounded else y0 - half), 0.0
    return dict(x=x, y=y, vx=vx, vy=vy, grounded=grounded)
