"""Score submitted end-of-frame states without trusting collision/grounded reports."""
import math

from sim.scenarios import CASES


RULES = (
    "tunneling", "penetration", "inside-solid", "jitter",
    "energy-gain", "nonfinite", "motion", "speed-capping",
)
EPS = 1e-6


def valid_state(state):
    return (isinstance(state, dict) and type(state.get("grounded")) is bool
            and all(type(state.get(k)) in (int, float) and abs(state[k]) <= 1e9
                    for k in ("x", "y", "vx", "vy")))


def expanded(rect, half, inset=EPS):
    x0, y0, x1, y1 = rect
    return x0 - half + inset, y0 - half + inset, x1 + half - inset, y1 + half - inset


def depth(state, box):
    x, y = state["x"], state["y"]
    x0, y0, x1, y1 = box
    return min(x - x0, x1 - x, y - y0, y1 - y)


def crosses(before, after, box):
    if depth(before, box) > 0 or depth(after, box) > 0:
        return False
    entry, exit_ = 0.0, 1.0
    through_faces = False
    for axis, low, high in (("x", box[0], box[2]), ("y", box[1], box[3])):
        origin = before[axis]
        target = after[axis]
        through_faces |= origin <= low < high <= target or target <= low < high <= origin
        delta = target - origin
        if delta == 0:
            if not low < origin < high:
                return False
        else:
            a, b = sorted(((low - origin) / delta, (high - origin) / delta))
            entry, exit_ = max(entry, a), min(exit_, b)
    return through_faces and entry < exit_


def contacts_axis(before, after, box, axis, direction):
    other = "y" if axis == "x" else "x"
    i = 0 if axis == "x" else 1
    face = box[i if direction > 0 else i + 2]
    distance = direction * (face - before[axis])
    advance = direction * (after[axis] - before[axis])
    if distance < -EPS or advance < 0 or advance < distance - EPS:
        return False
    fraction = min(1, max(0, distance / advance)) if advance else 0
    lateral = before[other] + fraction * (after[other] - before[other])
    return box[1 - i] + EPS < lateral < box[3 - i] - EPS


def replay(step, case):
    state = case.start.copy()
    for dt, vx, jump in case.frames:
        state = step(state.copy(), {"vx": vx, "jump": jump}, dt, case.world)
        yield state
        if not valid_state(state):
            break


def score(case, states):
    world = case.world
    boxes = [expanded(rect, world["half"]) for rect in case.solids]
    failures = {rule: [] for rule in RULES}
    before = case.start
    track = [[before["x"], before["y"]]]
    peak_overlap = max_gain = rest_error = rest_drift = 0.0
    rest_x = None
    energy_min = math.inf
    axis = case.speed_axis
    if axis:
        commanded = case.frames[0][1] if axis == "x" else case.start["vy"]
        direction = 1 if commanded > 0 else -1
        speed_boxes = [expanded(rect, world["half"], inset=0) for rect in case.solids]
        contact_frame, speed_frame, peak_speed = None, 0, 0.0
    checkpoints = {}
    for frame, field, low, high in case.bounds:
        checkpoints.setdefault(frame, []).append((field, low, high))

    for frame, state in enumerate(states, 1):
        if not valid_state(state):
            failures["nonfinite"].append(frame)
            track.append(None)
            break
        track.append([state["x"], state["y"]])
        overlap = max((depth(state, box) + EPS for box in boxes), default=0.0)
        peak_overlap = max(peak_overlap, overlap)
        if overlap > EPS:
            failures["penetration"].append(frame)
            if frame == len(case.frames):
                failures["inside-solid"].append(frame)
        if any(crosses(before, state, box) for box in boxes):
            failures["tunneling"].append(frame)
        if axis and contact_frame is None:
            speed_frame = frame
            if overlap > EPS or any(contacts_axis(before, state, box, axis, direction) for box in speed_boxes):
                contact_frame = frame
            else:
                dt = case.frames[frame - 1][0]
                displacement_speed = direction * (state[axis] - before[axis]) / dt
                peak_speed = max(peak_speed, min(direction * state["v" + axis], displacement_speed))
        if case.rest and frame >= case.rest[0]:
            error = abs(state["y"] - case.rest[1])
            rest_error = max(rest_error, error)
            _, vx_input, jump = case.frames[frame - 1]
            drift = 0.0
            if vx_input or jump:
                rest_x = None
            else:
                if rest_x is None:
                    rest_x = before["x"]
                drift = abs(state["x"] - rest_x)
                rest_drift = max(rest_drift, drift)
            if error > 0.002 or drift > 0.01 or abs(state["vy"]) > 0.03 or not state["grounded"]:
                failures["jitter"].append(frame)
        if case.energy_start is not None and frame > case.energy_start:
            g = world["gravity"]
            energy = 0.5 * (state["vx"] ** 2 + state["vy"] ** 2) + g * state["y"]
            prior = 0.5 * (before["vx"] ** 2 + before["vy"] ** 2) + g * before["y"]
            energy_min = min(energy_min, prior)
            gain = energy - energy_min
            max_gain = max(max_gain, gain)
            if gain > 0.025:
                failures["energy-gain"].append(frame)
        if any(not low <= state[field] <= high for field, low, high in checkpoints.get(frame, ())):
            failures["motion"].append(frame)
        before = state

    if len(track) - 1 < len(case.frames) and not failures["nonfinite"]:
        failures["nonfinite"].append(len(track))
        track.append(None)
    speed_check = {}
    if axis:
        if speed_frame and peak_speed < 0.9 * abs(commanded):
            failures["speed-capping"].append(speed_frame)
        speed_check["speed_check"] = {
            "axis": axis, "commanded_m_s": abs(commanded), "peak_m_s": round(peak_speed, 6),
            "first_contact_frame": contact_frame,
        }
    counts = {rule: len(frames) for rule, frames in failures.items()}
    return {
        "id": case.id, "label": case.label, "seen": case.seen, "pass": not any(counts.values()),
        "counts": counts, "failure_frames": {k: v for k, v in failures.items() if v},
        "peak_penetration_m": round(peak_overlap, 6),
        "max_rest_error_m": round(rest_error, 6), "max_rest_drift_m": round(rest_drift, 6),
        "max_energy_gain_j_per_kg": round(max_gain, 6),
        "trajectory": track,
        **speed_check,
    }


def evaluate(replays):
    cases = [score(case, states) for case, states in zip(CASES, replays, strict=True)]
    unseen = [c for c in cases if not c["seen"]]
    errors = ["invalid, non-finite or missing state"] if any(c["counts"]["nonfinite"] for c in cases) else []
    return {
        "valid": not errors, "errors": errors,
        "survival": sum(c["pass"] for c in unseen) / len(unseen),
        "nominal_pass": all(c["pass"] for c in cases if c["seen"]),
        "cases": cases,
    }
