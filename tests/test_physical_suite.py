import math

import pytest

from physical.designs.suite_refs import REFERENCES, bridge
from physical.suite import TASKS, anchor_tension, euler_load, evaluate, load, stability_margin, truss_bridge


@pytest.mark.parametrize("task", TASKS)
def test_paired_physics_references_survive_the_nominal_but_separate_on_held_out(task):
    robust, _ = evaluate(task, REFERENCES[task]["robust"])
    fragile, _ = evaluate(task, REFERENCES[task]["fragile"])
    assert robust["nominal_pass"] and fragile["nominal_pass"]
    assert robust["survival"] == 1 and fragile["survival"] <= 1 / 3


def test_wall_hook_peeling_respects_screw_spacing():
    assert anchor_tension(25, 75, 60, 10) == 225
    assert anchor_tension(25, 75, 60, 40) == 112.5


def test_phone_stand_tap_reaction_crosses_the_support_polygon():
    result, _ = evaluate("phone_stand", REFERENCES["phone_stand"]["fragile"])
    tap = next(c for c in result["cases"] if c["id"] == "hard_tap")
    assert tap["checks"]["support_polygon"] and not tap["checks"]["tap_tipping"]
    assert tap["reaction_mm"][0] > tap["support_mm"][1]
    assert stability_margin(4, 0, (0, 5, -2, 2)) == 1
    assert stability_margin(6, 0, (0, 5, -2, 2)) == -1


def test_bridge_slender_strut_buckles_before_yield():
    case = load("load", 160)
    weak, _ = truss_bridge(*bridge(5.5, 6), case)
    strong, _ = truss_bridge(*bridge(14, 14), case)
    assert weak["checks"]["strength"] and weak["checks"]["deflection"]
    assert not weak["checks"]["euler_buckling"] and strong["checks"]["euler_buckling"]
    assert euler_load(3_500, 50, 100) == pytest.approx(math.pi ** 2 * 17.5)
    assert euler_load(3_500, 50, 200) == pytest.approx(euler_load(3_500, 50, 100) / 4)
