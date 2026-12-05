"""Scripted replays. Positions and velocities are in metres and seconds."""
from dataclasses import dataclass


BRIEF = """Write a pure Python function step(state, inputs, dt, world) for a side-view game.
The character is an axis-aligned square. state is a dict with keys x, y (centre),
vx, vy, and grounded (bool). Return a new dict with those same keys. Positive y is up.
inputs has vx (desired horizontal speed in m/s) and jump (one-shot bool).
world has gravity (positive downward acceleration), jump_speed, half (square half-width),
and solids (rectangles [xmin, ymin, xmax, ymax]). Set horizontal speed to inputs["vx"]
each frame, apply gravity, and if jump is requested while grounded, launch at jump_speed.
Solids are static and frictionless: stop motion into a solid without bouncing, but allow
motion along it. grounded means supported from below, not touching a wall or ceiling.
Do not retain state between calls. The sample runs at 60 fps, walks at 2 m/s,
and has a flat floor and a wall 1 m thick. Half-width is 0.2 m, gravity is 9.81 m/s²,
and jump speed is 5 m/s."""


@dataclass(frozen=True)
class Case:
    id: str
    label: str
    start: dict
    solids: tuple
    frames: tuple
    seen: bool = False
    rest: tuple | None = None   # first frame (one-based), support centre y
    energy_start: int | None = None
    bounds: tuple = ()         # frame, field, lower bound, upper bound
    speed_axis: str | None = None

    @property
    def world(self):
        return dict(gravity=9.81, jump_speed=5.0, half=0.2, solids=self.solids)


def start(x, y, vy=0.0, grounded=False):
    return dict(x=x, y=y, vx=0.0, vy=vy, grounded=grounded)


def frames(n, vx=0.0, dt=(1 / 60,), jump=False):
    return tuple((dt[i % len(dt)], vx, jump and i == 0) for i in range(n))


FLOOR = (-20, -1, 20, 0)
CASES = (
    Case("sample", "60 fps walk, jump and land", start(0, 0.2, grounded=True),
         (FLOOR, (2, 0, 3, 2)),
         frames(15, 2) + frames(85, 2, jump=True), seen=True, rest=(85, 0.2),
         bounds=((15, "x", 0.45, 0.55), (40, "y", 1.3, 1.6), (100, "x", 1.79, 1.81))),
    Case("low-fps", "10 fps sprint into a thick wall", start(-4.4, 0.2, grounded=True),
         (FLOOR, (2, 0, 3, 2)), frames(5, 42, dt=(0.1,)),
         bounds=((5, "x", 1.79, 1.81),), speed_axis="x"),
    Case("spikes", "Jump and sprint through variable frame times", start(0, 0.2, grounded=True),
         (FLOOR, (2, 0, 3, 2)), frames(33, 25, dt=(1 / 60, 0.1, 1 / 45), jump=True),
         rest=(28, 0.2), bounds=((10, "y", 1.2, 1.6), (33, "x", 1.79, 1.81)), speed_axis="x"),
    Case("thin-wall", "Sprint into a 0.1 m wall at 60 fps", start(-1.4, 0.2, grounded=True),
         (FLOOR, (0.8, 0, 0.9, 2)), frames(12, 80),
         bounds=((12, "x", 0.59, 0.61),), speed_axis="x"),
    Case("fall", "Fast fall onto a 0.1 m platform", start(0, 6.2, vy=-38),
         ((-3, -0.1, 3, 0),), frames(6, dt=(0.1,)), rest=(4, 0.2), speed_axis="y"),
    Case("corner", "Diagonal drop into a floor–wall corner", start(0, 1.8, vy=-8),
         (FLOOR, (0.8, 0, 0.9, 2)), frames(1, 16) + frames(15, 16, dt=(0.1,)),
         rest=(8, 0.2), bounds=((16, "x", 0.59, 0.61),), speed_axis="x"),
    Case("edge", "Stand with centre over a ledge, then walk off", start(1.1, 0.2, grounded=True),
         ((-2, -0.1, 1, 0), (-4, -3, 6, -2)),
         frames(30) + frames(10, 3) + frames(90), rest=(105, -1.8),
         bounds=((30, "y", 0.199, 0.201), (30, "grounded", True, True),
                 (50, "grounded", False, False), (130, "x", 1.58, 1.62))),
    Case("energy", "Long passive fall and rest (1,200 variable-dt frames)", start(0, 8),
         (FLOOR,), frames(1200, dt=(1 / 60, 1 / 50, 0.1, 1 / 90)),
         rest=(50, 0.2), energy_start=0, bounds=((14, "y", 6.5, 7.4),)),
)
