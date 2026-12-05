import json, os, subprocess, sys

from app.leaderboard import leaderboard

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_page_builds_with_references_and_crosscheck():
    subprocess.run([sys.executable, os.path.join(ROOT, "app", "make_page.py")], check=True, cwd=ROOT)
    page = open(os.path.join(ROOT, "app", "index.html")).read()
    assert "Reference: robust" in page and "Reference: fragile" in page
    assert "Beam theory vs FEA" in page and "data:image/png;base64," in page


def test_leaderboard_reads_model_runs(tmp_path):
    def summ(name, cond, k, first, final, complete=True):
        d = tmp_path / f"{name}__{cond}__run{k}"
        d.mkdir()
        row = lambda s: {"nominal_pass": True, "beam_survival": s, "real_world_survival": s, "heldout_survival": s, "mass_g": 40}
        (d / "summary.json").write_text(json.dumps({"model": name, "condition": cond, "run": k, "complete": complete,
                                                    "first": row(first), "final": row(final)}))
    summ("m1", "tickets", 1, 0.2, 0.6)
    summ("m1", "tickets", 2, 0.4, 1.0)
    summ("m2", "tickets", 1, 0.0, 0.0, complete=False)
    rows = leaderboard(tmp_path)
    assert [r["model"] for r in rows] == ["m1"]
    assert rows[0]["runs"] == 2 and rows[0]["first_survival"] == 0.3 and rows[0]["final_survival"] == 0.8
