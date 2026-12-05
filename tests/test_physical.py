import runpy, os
import pytest
from physical.checker import evaluate, section_props, cut, BRIEF
from bracket_eval import grade_script, run_sandboxed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def design(name):
    d = runpy.run_path(os.path.join(ROOT, "physical", "designs", f"{name}.py"))
    return d["PROFILE"], d["WIDTH"]


def case(r, cid):
    return next(c for c in r["cases"] if c["id"] == cid)


def test_robust_vs_fragile_separated():
    rob, fra = evaluate(*design("robust")), evaluate(*design("fragile"))
    assert rob["nominal_pass"] and fra["nominal_pass"]   # both pass the tidy brief
    assert rob["survival"] >= 0.8
    assert fra["survival"] <= 0.2
    assert not case(fra, "lean2x")["pass"] and not case(fra, "tug")["pass"]


def test_section_properties_rectangle():
    s = section_props(cut([(0, 0), (100, 0), (100, -30), (0, -30)], 0, 10), 4)
    assert s["I"] == pytest.approx(4 * 30 ** 3 / 12)
    assert s["c"] == pytest.approx(15) and s["Iz"] == pytest.approx(30 * 4 ** 3 / 12)


def test_hand_calc_matches_uniform_beam():
    # uniform 45x2.5 plate: sigma = F L c / I, delta = F L^3 / (3 E I)
    r = evaluate(*design("fragile"))
    F, L, I, c = 5 * 9.81, 200, 2.5 * 45 ** 3 / 12, 22.5
    nom = case(r, "nominal")
    assert nom["min_sf"] == pytest.approx(50 / (F * (L - 0.5) * c / I), rel=1e-3)
    assert nom["tip_deflection_mm"] == pytest.approx(F * L ** 3 / (3 * 3500 * I), rel=0.01)


def test_mass_and_cost():
    r = evaluate(*design("fragile"))
    assert r["mass_g"] == pytest.approx(200 * 45 * 2.5 * 1.24e-3, rel=1e-3)
    assert r["cost_usd"] == pytest.approx(r["mass_g"] * 0.025, abs=1e-3)


# planted defects, one per rule
def test_defect_invalid_self_intersecting():
    r = evaluate([(0, 0), (200, -40), (200, 0), (0, -40)], 10)
    assert not r["valid"] and r["survival"] == 0


def test_defect_build_volume():
    r = evaluate([(0, 0), (200, 0), (200, -20), (0, -300)], 14)
    assert not r["fits_build"] and not r["nominal_pass"]


def test_defect_thin_wall():
    p, _ = design("robust")
    r = evaluate(p, 1.0)
    assert not r["thin_ok"] and not r["nominal_pass"]


def test_defect_weak_section():
    r = evaluate([(0, 0), (200, 0), (200, -12), (0, -12)], 12)
    assert not case(r, "nominal")["sf_ok"]


def test_defect_too_flexible():
    r = evaluate([(0, 0), (200, 0), (200, -30), (0, -30)], 6)
    nom = case(r, "nominal")
    assert nom["sf_ok"] and not nom["deflection_ok"]


def test_defect_short_arm():
    r = evaluate([(0, 0), (150, 0), (150, -60), (0, -60)], 14)
    assert not r["reaches_tip"] and r["survival"] == 0


def test_defect_hot_derating():
    rob = evaluate(*design("robust"))
    assert case(rob, "hot40")["min_sf"] == pytest.approx(case(rob, "nominal")["min_sf"] * 0.6, rel=1e-3)


def test_runner_sandbox(tmp_path):
    src = open(os.path.join(ROOT, "physical", "designs", "robust.py")).read()
    r = grade_script(src, str(tmp_path), "robust-test")
    assert r["survival"] == 1.0
    assert (tmp_path / "part.stl").exists() and (tmp_path / "part.png").exists()
    bad = grade_script("raise SystemExit(3)", str(tmp_path / "bad"), "bad")
    assert not bad["valid"]


def test_runner_timeout():
    import subprocess
    with pytest.raises(subprocess.TimeoutExpired):
        run_sandboxed("while True: pass\n", timeout=1)
