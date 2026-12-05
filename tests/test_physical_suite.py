import json
import math

import pytest

from physical import fem
from physical.designs.suite_refs import REFERENCES, bridge
from physical.quality import sharp_notches, unsupported_overhangs, web_thickness
from physical.suite import (
    TASKS, anchor_tension, euler_load, evaluate, hook, load, material, phone_stand, stability_margin,
    strength_checks, truss_bridge,
)


@pytest.mark.parametrize("task", REFERENCES)
def test_paired_physics_references_survive_the_nominal_but_separate_on_held_out(task):
    robust, _ = evaluate(task, REFERENCES[task]["robust"])
    fragile, _ = evaluate(task, REFERENCES[task]["fragile"])
    assert robust["nominal_pass"] and fragile["nominal_pass"]
    assert robust["survival"] == 1 and fragile["survival"] <= 1 / 3
    json.dumps((robust, fragile), allow_nan=False)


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


def test_hook_saddle_alignment_uses_real_geometry():
    shape = [(0, 0), (68, 0), (68, 7), (77, 7), (77, -19), (8, -51.3), (0, -51.3)]
    result, mesh = hook(shape, 16, load("nominal", 25))
    assert result["checks"]["strength"]
    assert mesh["xy"][mesh["load_nodes"]].tolist() == [[60, 0]]
    roof = [(0, 0.4), (68, 0.6), (68, 8), (76, 8), (76, -20), (8, -52), (0, -52)]
    with pytest.raises(fem.SimulationError, match="no physical upward contact"):
        hook(roof, 16, load("nominal", 25))


def test_bridge_alternating_case_checks_upward_only_buckling():
    nodes, members = bridge(14, 14)
    thin_deck = [(i, j, 4, 4) if max(i, j) <= 2 else (i, j, w, d) for i, j, w, d in members]
    down, _ = truss_bridge(nodes, thin_deck, load("loaded", 120))
    cycled, _ = truss_bridge(nodes, thin_deck, load("repeated", 120, cyclic=True))
    assert down["checks"]["euler_buckling"] and cycled["buckling_sf_down"] >= 2
    assert not cycled["checks"]["euler_buckling"] and cycled["buckling_sf_up"] < 2


def test_bridge_requires_deck_to_connect_supports_through_load():
    nodes, members = bridge(14, 14)
    assert truss_bridge(nodes, members, load("nominal", 30))[0]["checks"]["strength"]
    bracing_only = [(0, 4, 14, 14), (2, 3, 14, 14), *members[2:]]
    with pytest.raises(ValueError, match="deck must connect both supports"):
        truss_bridge(nodes, bracing_only, load("nominal", 30))


def test_phone_must_touch_the_seat_without_intersecting_stand():
    fixture = load("nominal", 0)
    stand, _ = phone_stand(*REFERENCES["phone_stand"]["robust"], fixture)
    buried_seat, _ = phone_stand([(0, 0), (100, 0), (100, 40), (0, 40)], 90, fixture)
    half_phone, _ = phone_stand([(0, 0), (100, 0), (100, 40), (20, 40), (15, 8), (0, 8)], 90, fixture)
    assert stand["checks"]["phone_clearance"]
    assert not buried_seat["checks"]["phone_clearance"] and not half_phone["checks"]["phone_clearance"]


def test_hook_requires_raised_retaining_lip_past_saddle():
    fixture = load("nominal", 25)
    with_lip, _ = hook(*REFERENCES["wall_hook"]["robust"], fixture)
    without_lip, _ = hook([(0, 0), (76, 0), (76, -20), (8, -52), (0, -52)], 16, fixture)
    assert with_lip["checks"]["retaining_lip"]
    assert without_lip["checks"]["strength"] and not without_lip["checks"]["retaining_lip"]


def test_wide_lip_cap_on_narrow_upright_retains_load():
    profile = [(0, 0), (68, 0), (68, 1), (64, 1), (64, 8), (82, 8), (82, 1),
               (70, 1), (70, 0), (78, 0), (78, -20), (8, -52), (0, -52)]
    result, _ = hook(profile, 16, load("nominal", 25))
    assert result["checks"]["retaining_lip"]


@pytest.mark.parametrize("right_shoulder", [[(76, 0)], []])
def test_sloped_lip_accepts_vertex_at_exact_minimum_height(right_shoulder):
    for height, expected in ((2.0, True), (1.99, False)):
        profile = [(0, 0), (68, 0), (76 if not right_shoulder else 72, height),
                   *right_shoulder, (76, -20), (8, -52), (0, -52)]
        result, _ = hook(profile, 16, load("nominal", 25))
        assert result["checks"]["retaining_lip"] is expected


def test_collinear_saddle_vertex_does_not_change_contact_or_result():
    profile, width = REFERENCES["wall_hook"]["robust"]
    split = [profile[0], (54.3, 0), (61.2, 0), *profile[1:]]
    assert fem._contact_span(split, 60, 0) == (0, 68)
    clean, a = hook(profile, width, load("nominal", 25))
    redundant, b = hook(split, width, load("nominal", 25))
    assert clean == redundant and a["n_elements"] == b["n_elements"]


def test_shelf_bracket_is_registered_with_unified_suite():
    assert "shelf_bracket" in TASKS
    result, fields = evaluate("shelf_bracket", ([(0, 0), (200, 0), (200, -60), (0, -60)], 14))
    assert result["nominal_pass"] and result["survival"] == 1
    assert len(fields) == len(TASKS["shelf_bracket"]["cases"])


@pytest.mark.parametrize(("task", "cid"), [("wall_hook", "heavy_bag"), ("truss_bridge", "heavy_cargo"),
                                             ("phone_stand", "hard_tap")])
def test_suite_plot_for_failure_is_cream_and_full_size(task, cid, tmp_path):
    from PIL import Image
    from physical.make_suite import case_status, plot_stand, plot_stress, stress_captions

    result, fields = evaluate(task, REFERENCES[task]["fragile"])
    case, field = next((case, field) for case, field in zip(result["cases"], fields) if case["id"] == cid)
    path = tmp_path / "failure.png"
    assert not case["pass"]
    if task == "phone_stand":
        assert "tap tipping" in case_status(case)
        plot_stand(case, path, "Fragile")
    else:
        title, subtitle = stress_captions(task, case, "Fragile")
        assert "FAIL" in title
        assert ("anchor pullout" if task == "wall_hook" else "euler buckling") in subtitle
        plot_stress(task, field, case, path, "Fragile")
    with Image.open(path) as image:
        assert image.size == (1600, 800)
        assert image.convert("RGB").getpixel((0, 0)) == (251, 249, 244)
