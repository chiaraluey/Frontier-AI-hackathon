import sys

import bestofn
from app import server
from realdata import regrade_v2
from run_design import extract_html


def test_extract_html_discards_think_blocks():
    internal = "<!doctype html><html><body>internal draft</body></html>"
    answer = "<!doctype html><html><body>final answer</body></html>"
    assert extract_html(f"<think>{internal}</think>{answer}") == answer


def test_empty_sample_regeneration_discards_its_old_grade(tmp_path, monkeypatch):
    model = "fixture/model"
    output = tmp_path / model.replace("/", "_")
    output.mkdir()
    sample = output / "sample_1.html"
    sample.write_text("")
    stale_grade = output / "sample_1.json"
    stale_grade.write_text('{"old": true}')
    for index in range(2, 9):
        (output / f"sample_{index}.html").write_text("<!doctype html><html></html>")

    monkeypatch.setattr(sys, "argv", [
        "bestofn.py", "--model", model, "--n", "8", "--out", str(tmp_path), "--generate-only",
    ])
    monkeypatch.setenv("MODAL_LLM_KEY", "test-key")
    monkeypatch.setattr(bestofn, "chat", lambda *args, **kwargs: {
        "choices": [{"message": {"content": "```html\n<!doctype html><html><body>fresh</body></html>\n```"}}]
    })

    bestofn.main()

    assert "fresh" in sample.read_text()
    assert not stale_grade.exists()


def test_visual_bestofn_does_not_enter_pipeline_inputs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(regrade_v2, "ROOT", tmp_path)
    monkeypatch.setenv("MODAL_LLM_KEY", "test-key")
    monkeypatch.setattr(bestofn, "chat", lambda *args, **kwargs: {
        "choices": [{"message": {"content": "<!doctype html><html></html>"}}]
    })
    monkeypatch.setattr(sys, "argv", [
        "bestofn.py", "--model", "fixture/model", "--screen", "bookings_chart", "--n", "1", "--generate-only",
    ])
    bestofn.main()
    assert (tmp_path / "results/visual_bestofn/bookings_chart_fixture_model/sample_1.html").is_file()
    legacy = tmp_path / "results/bestofn/bookings_chart_fixture_model"
    legacy.mkdir(parents=True)
    (legacy / "sample_1.html").touch()
    (legacy / "summary.json").write_text('{"screen":"bookings_chart","samples":[]}')
    assert server.bestofn_summaries() == []
    assert regrade_v2._inputs() == []
