import inspect
import subprocess
from dataclasses import replace

import pytest

from sim import naive, robust
from sim.checker import evaluate, replay, score
from sim.scenarios import CASES, Case, frames, start
from sim_eval import PROMPT, ask, extract, model_directory, model_replays


def test_robust_vs_naive_separated():
    good = evaluate(replay(robust.step, case) for case in CASES)
    bad = evaluate(replay(naive.step, case) for case in CASES)
    assert good["nominal_pass"] and bad["nominal_pass"]
    assert good["survival"] == 1
    assert bad["survival"] <= 3 / 7
    results = {case["id"]: case for case in bad["cases"]}
    for case_id in ("low-fps", "thin-wall", "fall", "corner"):
        assert results[case_id]["counts"]["tunneling"] > 0
    assert "0.1 m" not in PROMPT and all(case.label not in PROMPT for case in CASES if not case.seen)


SOLID = (1, -1, 2, 1)
BASE = Case("planted", "Planted defect", start(0, 0), (SOLID,), frames(2))
REST = replace(BASE, start=start(0, 0, grounded=True), rest=(1, 0.0))
LAST = replace(BASE, frames=frames(1))
PASSIVE = replace(BASE, energy_start=0)
MOTION = replace(BASE, bounds=((1, "x", 0.1, 0.3),))


@pytest.mark.parametrize(
    ("rule", "case", "broken", "clean", "failed_frame"),
    [
        ("tunneling", BASE, [dict(x=3), dict(x=3)], [dict(x=0.8), {}], 1),
        ("penetration", BASE, [dict(x=1.1), {}], [dict(x=0.8), {}], 1),
        ("inside-solid", LAST, [dict(x=1.1)], [dict(x=0.8)], 1),
        ("jitter", REST, [dict(y=0.01), {}], [dict(y=0.001), {}], 1),
        ("jitter", REST, [dict(x=0.006), dict(x=0.012)], [dict(x=0.006), dict(x=0.009)], 2),
        ("energy-gain", PASSIVE, [dict(y=-0.1), dict(y=-0.09)],
         [dict(y=-0.1), dict(y=-0.1)], 2),
        ("nonfinite", BASE, [dict(x=float("nan")), {}], [{}, {}], 1),
        ("motion", MOTION, [{}, {}], [dict(x=0.2), {}], 1),
    ],
)
def test_planted_defect(rule, case, broken, clean, failed_frame):
    def graded(overrides):
        return score(case, ({**case.start, **changes} for changes in overrides))

    positive, negative = graded(broken), graded(clean)
    assert not positive["pass"] and positive["failure_frames"][rule] == [failed_frame]
    assert set(positive["failure_frames"]) == ({rule, "penetration"} if rule == "inside-solid" else {rule})
    assert negative["pass"] and not negative["failure_frames"]


def test_commanded_motion_resets_rest_drift_baseline():
    case = replace(REST, frames=frames(1) + frames(1, 2) + frames(1))
    result = score(case, [{**case.start, "x": x} for x in (0.009, 0.042, 0.051)])
    assert result["pass"]
    assert result["max_rest_drift_m"] == 0.009


@pytest.mark.parametrize("case_id", ["low-fps", "fall"])
def test_capping_speed_fails_even_if_character_reaches_collider(case_id):
    case = next(case for case in CASES if case.id == case_id)

    def capped(state, inputs, dt, world):
        if case_id == "low-fps":
            inputs = {**inputs, "vx": inputs["vx"] * 0.3}
        else:
            state = {**state, "vy": max(state["vy"], case.start["vy"] / 2)}
        return robust.step(state, inputs, dt, world)

    clean = score(case, replay(robust.step, case))
    broken = score(case, replay(capped, case))
    assert clean["pass"]
    assert set(broken["failure_frames"]) == {"speed-capping"}
    for result in (clean, broken):
        speed = result["speed_check"]
        assert speed["first_contact_frame"] > 1
        assert (speed["peak_m_s"] >= 0.9 * speed["commanded_m_s"]) == result["pass"]
    assert broken["failure_frames"]["speed-capping"] == [broken["speed_check"]["first_contact_frame"]]


def test_speed_check_ignores_contact_frame_and_velocity_without_displacement():
    case = next(case for case in CASES if case.id == "low-fps")
    states = list(replay(robust.step, case))
    states[0] = {**states[0], "x": -2.5}
    states[1] = {**states[1], "vx": 42}
    graded = score(case, states)
    assert graded["failure_frames"] == {"speed-capping": [2]}
    assert graded["speed_check"]["peak_m_s"] == 19


def test_model_worker_replays_candidate_like_local_reference():
    script = inspect.getsource(robust).replace("import math", "")
    replays = model_replays(extract(f"```python\n{script}\n```"))
    assert replays == [list(replay(robust.step, case)) for case in CASES]


def test_model_worker_timeout():
    with pytest.raises(subprocess.TimeoutExpired):
        model_replays("def step(state, inputs, dt, world):\n    while True: pass", timeout=0.3)


def test_model_worker_rejects_imports():
    with pytest.raises(ValueError, match="could not be loaded"):
        model_replays("import os")


def test_model_worker_memory_limit():
    script = """
unused = "x" * (520 * 1024 ** 2)

def step(state, inputs, dt, world):
    return state
"""
    assert model_replays(script) == [[] for _ in CASES]


def test_runner_rejects_http_even_on_localhost():
    with pytest.raises(SystemExit, match="https"):
        ask("model", "http://localhost:1234/v1", "unused")


def test_model_output_names_cannot_escape_or_overwrite_references():
    names = ("", ".", "..", "../nested/model", "naive", "robust", "org/model", "org_model", "org%2Fmodel")
    paths = {model_directory(name) for name in names}
    assert len(paths) == len(names)
    for path in paths:
        assert path.parent.name == "sim"
        assert path.name not in ("", ".", "..", "naive", "robust")
