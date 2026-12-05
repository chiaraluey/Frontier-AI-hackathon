import errno
import io
import json
import queue
import re
import shutil
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.export_static import asset_path, export_static
import app.export_static as static_export
import app.server as server
import run_design
import run_eval
from app.leaderboard import leaderboard
from app.server import submit_grade
from physical import make_page
from realdata.screens import FEEDBACK, SCREENS, VIEWPORTS


def test_static_export_matches_server_api_outputs(tmp_path, monkeypatch):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    monkeypatch.setattr(server, "RESULTS", fixture)
    expected_meta = server.metadata()
    expected_leaderboard = leaderboard(fixture)
    design = expected_meta["designs"][0]
    design_id = design["id"]
    round_number = design["rounds"][0]["round"]
    dataset = expected_meta["datasets"][0]
    expected_result = server.result_data(design_id, round_number)
    expected_page = server.page_data(design_id, round_number, dataset)
    output = tmp_path / "site"

    export_static(fixture, output)

    meta_path = asset_path(output, "meta", [], "json")
    leaderboard_path = asset_path(output, "leaderboard", [], "json")
    result_path = asset_path(output, "result", [design_id, round_number], "json")
    page_path = asset_path(output, "page", [design_id, round_number, dataset], "html")
    assert meta_path.is_file()
    assert leaderboard_path.is_file()
    assert result_path.is_file()
    assert page_path.is_file()
    assert json.loads(meta_path.read_text()) == expected_meta
    assert json.loads(leaderboard_path.read_text()) == expected_leaderboard
    assert json.loads(result_path.read_text()) == expected_result
    assert page_path.read_text() == expected_page
    assert "window.STATIC=true" in (output / "index.html").read_text()


def test_static_export_removes_stale_api_assets(tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    output = tmp_path / "site"
    stale = output / "api" / "old" / "asset.json"
    stale.parent.mkdir(parents=True)
    stale.write_text("{}")

    export_static(fixture, output)

    assert not stale.exists()


def test_static_export_propagates_api_cleanup_failure(tmp_path, monkeypatch):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    output = tmp_path / "site"
    stale = output / "api" / "old"
    stale.mkdir(parents=True)

    real_cleanup = shutil.rmtree

    def fail_cleanup(path, *args, **kwargs):
        if Path(path) == stale:
            raise PermissionError("cleanup blocked")
        return real_cleanup(path, *args, **kwargs)

    monkeypatch.setattr(static_export.shutil, "rmtree", fail_cleanup)
    with pytest.raises(PermissionError, match="cleanup blocked"):
        export_static(fixture, output)


@pytest.mark.parametrize("fail_publish", [False, True])
def test_static_export_to_mount_does_not_remove_old_api_before_publish(tmp_path, monkeypatch, fail_publish):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    output = tmp_path / "mounted-site"
    obsolete = output / "api" / "obsolete.json"
    obsolete.parent.mkdir(parents=True)
    obsolete.write_text("{}")
    meta = output / "api" / "meta.json"
    meta.write_text('{"old": true}')
    real_replace = Path.replace

    def replace(path, destination):
        if destination.is_relative_to(output) and not path.is_relative_to(output):
            raise OSError(errno.EXDEV, "cross-device link")
        if fail_publish and destination == meta:
            raise PermissionError("publish blocked")
        return real_replace(path, destination)

    monkeypatch.setattr(Path, "replace", replace)
    if fail_publish:
        with pytest.raises(PermissionError, match="publish blocked"):
            export_static(fixture, output)
        assert meta.read_text() == '{"old": true}' and obsolete.exists()
    else:
        assert export_static(fixture, output) == output
        assert "designs" in json.loads(meta.read_text()) and not obsolete.exists()


def test_static_export_keeps_previous_site_when_build_fails(tmp_path, monkeypatch):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    output = tmp_path / "site"
    previous = {"index.html": "old home", "viewer.html": "old viewer", "api/meta.json": '{"old": true}'}
    for name, contents in previous.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
    monkeypatch.setattr(server, "page_data", lambda *_: None)

    with pytest.raises(RuntimeError, match="missing page"):
        export_static(fixture, output)

    assert {str(path.relative_to(output)): path.read_text() for path in output.rglob("*") if path.is_file()} == previous
    assert list(tmp_path.iterdir()) == [output]


def test_static_export_excludes_pasted_designs(tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    results = tmp_path / "results"
    shutil.copytree(fixture, results)
    pasted_id = "pipeline_pasted_fixture"
    pasted = results / pasted_id
    pasted.mkdir()
    source = next(fixture.glob("*/round_0.json")).parent
    shutil.copy(source / "round_0.json", pasted / "round_0.json")
    shutil.copy(source / "round_0.html", pasted / "round_0.html")
    output = tmp_path / "site"

    export_static(results, output)

    designs = json.loads((output / "api" / "meta.json").read_text())["designs"]
    assert pasted_id not in {design["id"] for design in designs}
    assert not (output / "api" / "result" / pasted_id).exists()
    assert not (output / "api" / "page" / pasted_id).exists()


def test_static_export_writes_sandbox_header(tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    output = tmp_path / "site"

    export_static(fixture, output)

    assert json.loads((output / "vercel.json").read_text()) == {
        "headers": [{
            "source": "/api/page/(.*)",
            "headers": [{
                "key": "Content-Security-Policy",
                "value": "sandbox allow-scripts",
            }],
        }],
    }


def test_static_exported_index_guards_stale_result_requests(tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    output = tmp_path / "site"

    export_static(fixture, output)

    index = (output / "viewer.html").read_text()
    assert "const token = ++pickToken;" in index
    assert "if (token !== pickToken) return;" in index
    assert "const token = ++loadToken;" in index
    assert "if (token !== loadToken) return;" in index


def test_static_exported_index_handles_failed_result_requests(tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    output = tmp_path / "site"

    export_static(fixture, output)

    index = (output / "viewer.html").read_text()
    assert "async function getJSON(url)" in index
    assert "if (!response.ok) throw new Error(response.status + ' ' + url);" in index
    assert "Couldn't load this result (" in index
    assert "$('view').src = 'about:blank';" in index


def _write_summary(root, directory, model, condition, rounds, complete=None):
    path = root / directory
    path.mkdir(parents=True)
    summary = {
        "model": model,
        "condition": condition,
        "rounds": rounds,
    }
    if complete is not None:
        summary["complete"] = complete
    (path / "summary.json").write_text(json.dumps(summary))


def _round(real, feedback, heldout, newly_broken=0, f1=None):
    value = {
        "real_data_survival": real,
        "feedback_survival": feedback,
        "heldout_survival": heldout,
        "newly_broken": newly_broken,
    }
    if f1 is not None:
        value["prediction"] = {"f1": f1}
    return value


def test_leaderboard_aggregates_runs_and_excludes_reference_and_pasted(tmp_path):
    model = "openai/gpt-5.2"
    shutil.copytree(Path(__file__).parent / "fixtures" / "leaderboard", tmp_path, dirs_exist_ok=True)
    _write_summary(tmp_path, "pipeline_openai_gpt-5.2__tickets__incomplete", model, "tickets", [
        _round(1, 1, 1), _round(1, 1, 1, 0, 1),
    ], complete=False)
    _write_summary(tmp_path, "pipeline_reference", "hand-made", "reference", [
        _round(1, 1, 1), _round(1, 1, 1),
    ])
    _write_summary(tmp_path, "pipeline_pasted_123", "pasted", "tickets", [
        _round(1, 1, 1), _round(1, 1, 1),
    ])

    rows = leaderboard(tmp_path)
    assert len(rows) == 2
    tickets = next(row for row in rows if row["condition"] == "tickets")
    assert tickets["model"] == model and tickets["n_runs"] == 2
    assert tickets["first_design_survival"] == {"mean": .625, "min": .5, "max": .75}
    assert tickets["final_survival"] == {"mean": .625, "min": .5, "max": .75}
    assert tickets["final_feedback_survival"] == {"mean": .625, "min": .5, "max": .75}
    assert tickets["final_heldout_survival"] == {"mean": .625, "min": .5, "max": .75}
    assert tickets["heldout_gain"] == {"mean": .25, "min": 0, "max": .5}
    assert tickets["mean_prediction_f1"] == {"mean": .7, "min": .6, "max": .8}
    assert tickets["newly_broken_total"] == {"mean": 1.5, "min": 1, "max": 2}


def test_grade_queue_limit_is_enforced_without_a_browser():
    jobs_queue = queue.Queue(maxsize=1)
    jobs = {}

    first = submit_grade("<html></html>", jobs, jobs_queue)
    assert first.startswith("pipeline_pasted_")
    assert jobs[first]["status"] == "queued"
    with pytest.raises(queue.Full):
        submit_grade("<html></html>", jobs, jobs_queue)


def test_grade_endpoint_returns_429_when_queue_is_full(monkeypatch):
    jobs_queue = queue.Queue(maxsize=1)
    jobs_queue.put(("already-queued", "<html></html>"))
    monkeypatch.setattr(server, "GRADE_QUEUE", jobs_queue)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        request = urllib.request.Request(
            f"http://127.0.0.1:{httpd.server_port}/api/grade",
            data=b"<html></html>",
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request)
        assert error.value.code == 429
        assert "queue is full" in json.loads(error.value.read())["error"]
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


@pytest.mark.parametrize(("headers", "body", "delay"), [
    ({"Retry-After": "7"}, "rate limited", 7),
    ({}, "rate limited; Retry after 43s", 43),
])
def test_chat_retries_rate_limit_then_returns_success(monkeypatch, headers, body, delay):
    calls, sleeps = [], []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return b'{"ok":true}'

    def urlopen(request, timeout):
        calls.append(request)
        if len(calls) == 1:
            raise urllib.error.HTTPError(
                request.full_url, 429, "Too Many Requests", headers, io.BytesIO(body.encode()),
            )
        return Response()

    monkeypatch.setattr(run_eval.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(run_eval.time, "sleep", sleeps.append)

    assert run_eval.chat("https://example.test/v1", "secret", {}) == {"ok": True}
    assert len(calls) == 2
    assert sleeps == [delay]


def test_chat_does_not_retry_insufficient_funds(monkeypatch):
    calls, sleeps = [], []

    def urlopen(request, timeout):
        calls.append(request)
        raise urllib.error.HTTPError(
            request.full_url, 402, "Payment Required", {}, io.BytesIO(b"insufficient_funds"),
        )

    monkeypatch.setattr(run_eval.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(run_eval.time, "sleep", sleeps.append)

    with pytest.raises(RuntimeError, match=r"HTTP 402: insufficient_funds"):
        run_eval.chat("https://example.test/v1", "secret", {})
    assert len(calls) == 1
    assert sleeps == []


def _grade_result(has_problem):
    datasets = SCREENS["pipeline"]["datasets"]()
    issue_dataset = next(iter(FEEDBACK))
    cells = []
    for dataset in datasets:
        for device in VIEWPORTS:
            broken = has_problem and dataset == issue_dataset and device == "phone"
            cells.append({
                "dataset": dataset,
                "device": device,
                "layout": {"text-cut-off": 1} if broken else {},
                "truth": {},
                "examples": [{"rule": "text-cut-off", "detail": "clipped"}] if broken else [],
            })
    pairs = [["text-cut-off", "phone"]] if has_problem else []
    return {
        "demo_clean": True,
        "real_data_survival": .9 if has_problem else 1,
        "layout_survival": .9 if has_problem else 1,
        "truth_survival": 1,
        "problems_remaining": int(has_problem),
        "problem_device_pairs": pairs,
        "cells": cells,
    }


def test_run_design_resume_continues_from_last_round(tmp_path, monkeypatch):
    model = "fixture/model"
    output = tmp_path / "pipeline_fixture_model__tickets__run1"
    output.mkdir()
    first_result = _grade_result(True)
    first_round = {
        "round": 0,
        "valid_html": True,
        "demo_clean": True,
        "real_data_survival": .9,
        "layout_survival": .9,
        "truth_survival": 1,
        "problems_remaining": 1,
        "feedback_survival": .9,
        "heldout_survival": .9,
    }
    (output / "round_0.html").write_text("<html>first</html>")
    (output / "round_0.json").write_text(json.dumps(first_result))
    (output / "summary.json").write_text(json.dumps({
        "model": model,
        "condition": "tickets",
        "run": 1,
        "start": "paired.html",
        "screen": "pipeline",
        "feedback_situations": sorted(FEEDBACK),
        "heldout_situations": [],
        "rounds": [first_round],
        "complete": False,
    }))
    monkeypatch.setattr(sys, "argv", [
        "run_design.py", "--model", model, "--out", str(tmp_path), "--resume", "--rounds", "1",
        "--start", "this-file-must-not-be-read.html",
    ])
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "not-used")

    prompts = []

    def fake_chat(base, key, body):
        prompts.append(body["messages"][1]["content"])
        content = ('```json\n[{"problem":"text-cut-off","device":"phone"}]\n```'
                   if len(prompts) == 1
                   else "```html\n<!doctype html><html><body>revised</body></html>\n```")
        return {"choices": [{"message": {"content": content}}]}

    class Browser:
        def close(self):
            pass

    class PlaywrightContext:
        def __enter__(self):
            return SimpleNamespace(chromium=SimpleNamespace(launch=Browser))

        def __exit__(self, *args):
            return None

    monkeypatch.setattr(run_design, "chat", fake_chat)
    monkeypatch.setattr(run_design, "grade_page", lambda html, screen, browser: _grade_result(False))
    monkeypatch.setattr(run_design, "sync_playwright", PlaywrightContext)

    run_design.main()

    summary = json.loads((output / "summary.json").read_text())
    assert len(prompts) == 2
    assert (output / "round_1.html").read_text().find("revised") >= 0
    assert (output / "round_1.json").exists()
    assert summary["complete"] is True
    assert len(summary["rounds"]) == 2
    assert summary["rounds"][1]["round"] == 1
    assert summary["start"] == "paired.html"


def test_static_export_includes_validity_page(tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    output = tmp_path / "site"

    export_static(fixture, output)

    validity = (output / "validity.html").read_text()
    assert "Does the grader actually work?" in validity
    assert json.loads((output / "validity.json").read_text())["planted"]["rows"]
    assert 'href="../validity.html"' in (server.ROOT / "app" / "archive" / "crm.html").read_text()


def test_static_index_is_physics_only(tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"
    output = export_static(fixture, tmp_path / "site")
    index = (output / "index.html").read_text()
    assert 'href="#validation"' in index and 'id="validation"' in index
    assert "Does an AI design survive outside the brief?" in index
    body = index.split("<body>", 1)[1]
    assert "Tally &amp; Rule" not in body and 'href="viewer.html"' not in body


def _save_physical_sample(results):
    sample = results / "new_model" / "sample_1"
    sample.mkdir(parents=True)
    (sample / "result.json").write_text(json.dumps({
        "model": "New Physics Model", "valid": False, "nominal_pass": False,
        "survival": 0.0, "cases": [], "errors": ["script failed: timeout"],
    }))


def test_static_export_includes_new_physical_model(tmp_path, monkeypatch):
    results = tmp_path / "physical"
    monkeypatch.setattr(make_page, "RESULTS", results)
    _save_physical_sample(results)
    fixture = Path(__file__).parent / "fixtures" / "leaderboard"

    output = export_static(fixture, tmp_path / "site")

    for name in ("index.html", "physical.html"):
        page = (output / name).read_text()
        assert "New Physics Model" in page and "Not run · script failed: timeout" in page


def test_physical_page_skips_and_logs_unreadable_results(tmp_path, monkeypatch, caplog):
    results = tmp_path / "physical"
    monkeypatch.setattr(make_page, "RESULTS", results)
    _save_physical_sample(results)
    unreadable = [
        results / "new_model" / "sample_2" / "result.json",
        results / "new_model" / "summary.json",
        results / "legacy" / "result.json",
    ]
    for path in unreadable:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"model":')

    page = make_page.build_page()

    assert "New Physics Model" in page and "Sample 1" in page and "Sample 2" not in page
    assert all(f"Skipping unreadable JSON file {path}" in caplog.text for path in unreadable)


def test_server_picks_up_new_physical_model_after_startup(tmp_path, monkeypatch):
    results = tmp_path / "physical"
    monkeypatch.setattr(make_page, "RESULTS", results)
    with ThreadingHTTPServer(("127.0.0.1", 0), server.H) as httpd:
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{httpd.server_port}"
        try:
            with urllib.request.urlopen(url + "/", timeout=5) as response:
                assert "No model runs saved yet" in response.read().decode()
            _save_physical_sample(results)
            for path in ("/", "/index.html", "/physical.html"):
                with urllib.request.urlopen(url + path, timeout=5) as response:
                    assert "New Physics Model" in response.read().decode()
        finally:
            httpd.shutdown()
            thread.join()


def test_archived_dashboard_local_links_resolve():
    archive = server.ROOT / "app" / "archive" / "crm.html"
    body = archive.read_text().split("<body>", 1)[1]
    links = {path for path in re.findall(r'(?:href|src)="([^"]+)"', body)
             if not path.startswith(("#", "/", "https://"))}
    assert {"../viewer.html", "../validity.html", "../physical.html", "../assets/example_sample.png"} <= links
    assert all((archive.parent / relative).is_file() for relative in links)
