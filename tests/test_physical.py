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
    # beam cross-check on the uniform 47x2.5 plate: sigma = F L c / I, delta = F L^3 / (3 E I)
    r = evaluate(*design("fragile"))
    F, L, I, c = 5 * 9.81, 200, 2.5 * 47 ** 3 / 12, 23.5
    nom = case(r, "nominal")
    assert nom["beam_sf"] == pytest.approx(50 / (F * (L - 0.5) * c / I), rel=1e-3)
    assert nom["beam_deflection_mm"] == pytest.approx(F * L ** 3 / (3 * 3500 * I), rel=0.01)
    assert nom["method"] == "fem"
    assert nom["min_sf"] == pytest.approx(nom["beam_sf"], rel=0.15)        # FEM agrees with beam theory
    assert nom["tip_deflection_mm"] == pytest.approx(nom["beam_deflection_mm"], rel=0.10)


def test_fem_matches_beam_theory_and_converges():
    from physical.fem import cantilever_validation
    rows = cantilever_validation()
    assert len(rows) == 3
    for r in rows:
        assert abs(r["delta_err"]) < 0.10 and abs(r["sigma_err"]) < 0.15
    assert rows[-1]["elements"] > rows[0]["elements"]


def test_mass_and_cost():
    r = evaluate(*design("fragile"))
    assert r["mass_g"] == pytest.approx(200 * 47 * 2.5 * 1.24e-3, rel=1e-3)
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


def test_defect_forked_prongs_not_composite():
    # two 6 mm prongs 40 mm apart joined only at the wall: composite I would be far too high
    fork = [(0, 0), (200, 0), (200, -6), (10, -6), (10, -40), (200, -40), (200, -46), (0, -46)]
    s = section_props(cut(fork, 0, 50), 10)
    assert s["prongs"] == 2 and s["I"] == pytest.approx(2 * 10 * 6 ** 3 / 12)
    assert not case(evaluate(fork, 10), "nominal")["sf_ok"]


def test_defect_no_mount_contact():
    off_wall = [(5, 0), (200, 0), (200, -20), (5, -120)]
    below_seat = [(0, -10), (200, -10), (200, -30), (0, -130)]
    assert not evaluate(off_wall, 14)["nominal_pass"]
    assert not evaluate(below_seat, 14)["mount_ok"]


def test_stl_outward_and_closed_profile(tmp_path):
    from physical.render import write_stl
    p, w = design("robust")
    for prof in (p, p[::-1], p + [p[0]]):
        assert evaluate(prof, w)["survival"] == 1.0
        f = tmp_path / "a.stl"
        write_stl(prof, w, str(f))
        vs = [tuple(map(float, l.split()[1:])) for l in f.read_text().splitlines() if l.strip().startswith("vertex")]
        vol = 0.0
        for i in range(0, len(vs), 3):
            a, b, c = vs[i:i + 3]
            vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
        assert vol == pytest.approx(evaluate(p, w)["volume_mm3"], rel=1e-6)   # positive => outward


def test_rerun_clears_stale_files(tmp_path):
    src = open(os.path.join(ROOT, "physical", "designs", "robust.py")).read()
    grade_script(src, str(tmp_path), "m")
    grade_script("raise SystemExit(3)", str(tmp_path), "m")
    assert not (tmp_path / "part.stl").exists() and not (tmp_path / "part.png").exists()


def test_vertex_touching_cut_is_one_interval():
    # V-notch whose apex sits exactly on the cut line x = 50
    prof = [(0, 0), (40, 0), (50, -10), (60, 0), (200, 0), (200, -40), (0, -40)]
    assert cut(prof, 0, 50) == [(-40.0, -10.0)]
    assert cut([(0, 0), (10, 0), (10, -5), (5, -5), (5, -10), (10, -10), (10, -15), (0, -15)], 0, 7) == [(-15.0, -10.0), (-5.0, 0.0)]
