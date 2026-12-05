import math

import pytest

from physical.designs.suite_refs import REFERENCES, bridge
from physical.quality import sharp_notches, unsupported_overhangs, web_thickness
from physical.suite import (
    TASKS, anchor_tension, euler_load, evaluate, hook, load, material, stability_margin,
    strength_checks, truss_bridge,
)


@pytest.mark.parametrize("task", TASKS)
def test_paired_physics_references_survive_the_nominal_but_separate_on_held_out(task):
    robust, _ = evaluate(task, REFERENCES[task]["robust"])
    fragile, _ = evaluate(task, REFERENCES[task]["fragile"])
    assert robust["nominal_pass"] and fragile["nominal_pass"]
    assert robust["survival"] == 1 and fragile["survival"] <= 1 / 3


def test_wall_hook_peeling_respects_screw_spacing():
    assert anchor_tension(25, 75, 60, 10) == 225
    assert anchor_tension(25, 75, 60, 40) == 112.5
    case = load("peel_defect", 25, outward_n=130)
    fragile, _ = hook(*REFERENCES["wall_hook"]["fragile"], case)
    robust, _ = hook(*REFERENCES["wall_hook"]["robust"], case)
    assert fragile["checks"]["strength"] and not fragile["checks"]["anchor_pullout"]
    assert robust["checks"]["anchor_pullout"]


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


def test_thin_web_with_clean_twin():
    def web(height):
        return [(0, 0), (20, 0), (20, 10), (12, 10), (12, height),
                (8, height), (8, 10), (0, 10)]

    assert web_thickness(web(0.8), 4) < 1.2
    assert web_thickness(web(2), 4) >= 1.2


def test_sharp_notch_with_clean_twin():
    def notch(half_width):
        return [(0, 0), (20, 0), (20, 10), (10 + half_width, 10),
                (10, 5), (10 - half_width, 10), (0, 10)]

    assert sharp_notches(notch(1)) == [(10, 5)]
    assert not sharp_notches(notch(5))


def test_unsupported_overhang_with_clean_twin():
    def ramp(run):
        return [(0, 0), (10, 0), (10 + run, 5), (0, 5)]

    assert unsupported_overhangs(ramp(8))[0][2] > 45
    assert not unsupported_overhangs(ramp(5))


@pytest.mark.parametrize(("options", "stress", "factor"), [
    ({"temp_c": 40}, 17, 0.6), ({"temp_c": 60}, 8, 0.25), ({"across": True}, 14, 1.0),
])
def test_material_derating_turns_strength_pass_into_failure(options, stress, factor):
    base = load("room", 1)
    derated = load("derated", 1, **options)
    E0, yield0 = material(base)
    E, sy = material(derated)
    assert E == pytest.approx(E0 * factor)
    assert sy == pytest.approx(yield0 * factor * (0.5 if options.get("across") else 1))
    assert strength_checks(stress, 0, 1, yield0, base)["strength"]
    assert not strength_checks(stress, 0, 1, sy, derated)["strength"]


def test_fatigue_fails_below_static_yield_limit_with_clean_twin():
    cycle = load("alternating", 1, cyclic=True)
    assert strength_checks(14, 0, 1, 50, cycle)["fatigue"]
    defect = strength_checks(16, 0, 1, 50, cycle)
    assert defect["strength"] and not defect["fatigue"]
