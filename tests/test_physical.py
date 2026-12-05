import json, os, runpy, urllib.request
from stat import S_IMODE
import numpy as np
import pytest
from physical import fem
from physical.checker import evaluate, section_props, cut, BRIEF, CASES
from bracket_eval import ask, grade_script, run_sandboxed, sample_output_dir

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


def test_simply_supported_fem_matches_uniform_load_theory():
    rows = fem.simply_supported_validation()
    assert len(rows) == 3
    assert all(a["elements"] < b["elements"] for a, b in zip(rows, rows[1:]))
    assert all(abs(row["delta_err"]) < 0.1 and abs(row["sigma_err"]) < 0.15 for row in rows)
    assert abs(rows[-1]["sigma_err"]) < abs(rows[0]["sigma_err"])


def test_mass_and_cost():
    r = evaluate(*design("fragile"))
    assert r["mass_g"] == pytest.approx(200 * 47 * 2.5 * 1.24e-3, rel=1e-3)
    assert r["cost_usd"] == pytest.approx(r["mass_g"] * 0.025, abs=1e-3)


def test_fem_heatmap_colors_overloaded_elements_red(tmp_path):
    from PIL import Image
    from physical.render import render_fem

    path = tmp_path / "overloaded.png"
    load = next(c for c in CASES if c["id"] == "lean4x")
    render_fem(*design("fragile"), load, path, "fragile")
    with Image.open(path) as image:
        assert image.size == (1600, 800)
        pixels = np.array(image.convert("RGB"))
    assert tuple(pixels[0, 0]) == (251, 249, 244)
    assert np.sum(np.all(pixels == [210, 60, 44], axis=2)) > 100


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


def test_defect_arm_shorter_than_mid_window_skips_fem(monkeypatch):
    def unexpected_solve(*args, **kwargs):
        pytest.fail("should not solve a geometry that fails the reach check")

    monkeypatch.setattr(fem, "solve", unexpected_solve)
    r = evaluate([(0, 0), (80, 0), (80, -30), (0, -30)], 12)
    assert r["valid"] and r["survival"] == 0
    assert not r["nominal_pass"] and not case(r, "mid2x")["geometry_ok"]
    assert case(r, "mid2x")["method"] == "not run"


def test_defect_no_shelf_seat_in_mid_window():
    profile = [(0, 0), (80, 0), (80, -10), (120, -10), (120, 0), (200, 0), (200, -40), (0, -40)]
    with pytest.raises(fem.SimulationError, match="no shelf-seat nodes in mid-load window"):
        fem.solve(profile, 12, 3500, "mid", a=100)
    r = evaluate(profile, 12)
    assert not r["nominal_pass"] and "no shelf-seat nodes" in r["errors"][0]


def test_fem_mesh_does_not_bridge_subcell_notch():
    profile = [(0, 0), (8.1, 0), (8.1, -7.4), (8.4, -7.4), (8.4, 0), (20, 0), (20, -10), (0, -10)]
    xy, tris, _ = fem.mesh(profile, h=2)
    lower = xy[tris].min(axis=1)
    upper = xy[tris].max(axis=1)
    assert len(tris) > 0
    assert not np.any((lower[:, 0] < 8.4) & (upper[:, 0] > 8.1) & (upper[:, 1] > -7.4))


@pytest.mark.parametrize(("load", "a"), [("tip", None), ("mid", 100)])
def test_fem_load_and_displacement_use_only_top_prong(load, a):
    fork = [(0, 0), (200, 0), (200, -20), (10, -20), (10, -40), (200, -40), (200, -60), (0, -60)]
    r = fem.solve(fork, 10, 3500, load, a=a, h=2)
    assert np.allclose(r["xy"][r["load_nodes"], 1], 0)
    assert np.allclose(r["xy"][r["tip_nodes"], 1], 0)
    assert r["tip_deflection"] == pytest.approx(-r["u"][2 * r["tip_nodes"][0] + 1])


def test_fem_load_and_displacement_use_shelf_depth_not_arm_end():
    profile = [(0, 0), (217, 0), (217, -40), (0, -40)]
    r = fem.solve(profile, 10, 3500, h=2)
    assert len(r["load_nodes"]) == 2  # x = 200 falls between grid nodes
    assert r["load_weights"] @ r["xy"][r["load_nodes"], 0] == pytest.approx(200)
    assert r["tip_weights"] @ r["xy"][r["tip_nodes"], 0] == pytest.approx(200)
    expected = 200 ** 3 / (3 * 3500 * (10 * 40 ** 3 / 12))
    assert r["tip_deflection"] == pytest.approx(expected, rel=0.1)
    notch = [(0, 0), (199.7, 0), (199.7, -2), (200.3, -2), (200.3, 0), *profile[1:]]
    with pytest.raises(fem.SimulationError, match="no shelf-seat contact"):
        fem.solve(notch, 10, 3500, h=2)


def test_defect_hot_derating():
    rob = evaluate(*design("robust"))
    assert case(rob, "hot40")["min_sf"] == pytest.approx(case(rob, "nominal")["min_sf"] * 0.6, rel=1e-3)


def test_runner_sandbox(tmp_path):
    src = open(os.path.join(ROOT, "physical", "designs", "robust.py")).read()
    r = grade_script(src, str(tmp_path), "robust-test")
    assert r["survival"] == 1.0
    assert (tmp_path / "part.stl").exists() and (tmp_path / "part.png").exists()
    bad = grade_script("raise SystemExit(3)", str(tmp_path / "bad"), "bad", sample=3, temperature=1.0)
    assert not bad["valid"]
    assert bad["sample"] == 3 and bad["temperature"] == 1.0


def test_ask_forwards_temperature(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"choices":[{"message":{"content":"script"}}]}'

    class Opener:
        def open(self, request, timeout):
            captured["body"] = json.loads(request.data)
            return Response()

    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: Opener())
    assert ask("model", "https://example.test/v1", "key", temperature=1.0) == "script"
    assert captured["body"]["temperature"] == 1.0


def test_sample_output_dirs_are_independent():
    first = sample_output_dir("Qwen/Qwen3-Coder-30B-A3B-Instruct", 1)
    second = sample_output_dir("Qwen/Qwen3-Coder-30B-A3B-Instruct", 2)
    assert first != second
    assert first.endswith("Qwen_Qwen3-Coder-30B-A3B-Instruct/sample_1")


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


def test_grade_keeps_previous_result_until_atomically_replaced(tmp_path, monkeypatch):
    result = tmp_path / "result.json"
    result.write_text('{"model": "previous"}')

    def interrupted_replace(source, dest):
        assert dest == result and source != dest and source.parent == dest.parent
        assert json.loads(source.read_text())["model"] == "new"
        assert json.loads(dest.read_text())["model"] == "previous"
        raise OSError("interrupted replacement")

    monkeypatch.setattr(os, "replace", interrupted_replace)
    with pytest.raises(OSError, match="interrupted replacement"):
        grade_script("raise SystemExit(3)", tmp_path, "new")
    assert json.loads(result.read_text())["model"] == "previous"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["result.json", "script.py"]


def test_atomic_grade_json_respects_umask(tmp_path):
    sample = tmp_path / "sample_1"
    previous = os.umask(0o027)
    try:
        grade_script("raise SystemExit(3)", sample, "model", sample=1)
    finally:
        os.umask(previous)
    assert S_IMODE((sample / "result.json").stat().st_mode) == 0o640
    assert S_IMODE((tmp_path / "summary.json").stat().st_mode) == 0o640


def test_rerun_rebuilds_summary_from_all_saved_samples(tmp_path):
    src = open(os.path.join(ROOT, "physical", "designs", "robust.py")).read()
    grade_script(src, tmp_path / "sample_2", "model", sample=2)
    summary = tmp_path / "summary.json"
    assert json.loads(summary.read_text())["mean"] == 1
    grade_script(src, tmp_path / "sample_10", "model", sample=10)
    assert json.loads(summary.read_text())["n"] == 2
    grade_script("raise SystemExit(3)", tmp_path / "sample_2", "model", sample=2)
    result = json.loads(summary.read_text())
    assert result["mean"] == 0.5 and result["valid_designs"] == result["n"] - 1 == 1
    assert result["survival_per_sample"] == {"2": 0.0, "10": 1.0}
    assert [row["sample"] for row in result["samples"]] == [2, 10]


def test_model_cards_show_only_grades_and_renders_on_disk(tmp_path):
    from PIL import Image
    from physical.make_page import model_cards

    folder = tmp_path / "model"
    first, second = folder / "sample_1", folder / "sample_2"
    first.mkdir(parents=True)
    second.mkdir()
    (first / "result.json").write_text(json.dumps({
        "model": "fixture", "survival": 0.8, "valid": True, "nominal_pass": True,
        "cases": [{"id": "lean4x", "pass": False}, {"id": "tug", "pass": True}],
    }))
    (second / "result.json").write_text(json.dumps({
        "model": "fixture", "survival": 0, "valid": False, "nominal_pass": False,
        "cases": [], "errors": ["script failed"],
    }))
    (folder / "summary.json").write_text(json.dumps({"model": "fixture", "mean": 0.3, "n": 3}))
    Image.new("RGB", (1, 1)).save(first / "part.png")
    cards = model_cards(tmp_path)
    assert len(cards) == 1
    page = cards[0]
    assert "fixture" in page and "40.0%</b> mean survival · 2 samples" in page
    assert "Sample 1</th><td>80.0%</td><td>lean4x" in page
    assert "Sample 2</th><td>0.0%</td><td>Not run · script failed" in page
    assert "tug" not in page and "Sample 3" not in page and page.count("data:image/png;base64,") == 1


def test_model_card_shows_geometry_rejection_instead_of_load_failures(tmp_path):
    from physical.make_page import model_cards

    sample = tmp_path / "model" / "sample_1"
    sample.mkdir(parents=True)
    grade_script("PROFILE = [(0, 0), (100, 0), (100, -20), (0, -20)]\nWIDTH = 10",
                 sample, "model", sample=1)
    page, = model_cards(tmp_path)
    assert "Not run · does not reach shelf tip (200 mm)" in page
    assert not any(case["id"] in page for case in CASES)
    assert "data:image/png;base64," in page


def test_summary_separates_load_failures_from_geometry_invalid_and_timeout():
    from physical.model_results import summarize

    geometry = evaluate([(0, 0), (100, 0), (100, -20), (0, -20)], 10)
    invalid = evaluate([], 10)
    timed_out = {**invalid, "errors": ["script failed: timeout"]}
    simulated = evaluate(*design("fragile"))
    summary = summarize("model", [(i, None, result) for i, result in
                                  enumerate((geometry, invalid, timed_out, simulated), 1)])
    assert summary["rejected_samples"] == [
        {"sample": 1, "reasons": ["does not reach shelf tip (200 mm)",
                                   "missing bracket section at x = 100.5 mm (100 missing sections)"]},
        {"sample": 2, "reasons": invalid["errors"]},
        {"sample": 3, "reasons": ["script failed: timeout"]},
    ]
    assert all(not row["failed_cases"] for row in summary["samples"][:3])
    assert summary["failed_unseen_load_cases"] == {
        case["id"]: int(not case["pass"]) for case in simulated["cases"] if not case["seen"]
    }


def test_vertex_touching_cut_is_one_interval():
    # V-notch whose apex sits exactly on the cut line x = 50
    prof = [(0, 0), (40, 0), (50, -10), (60, 0), (200, 0), (200, -40), (0, -40)]
    assert cut(prof, 0, 50) == [(-40.0, -10.0)]
    assert cut([(0, 0), (10, 0), (10, -5), (5, -5), (5, -10), (10, -10), (10, -15), (0, -15)], 0, 7) == [(-15.0, -10.0), (-5.0, 0.0)]
