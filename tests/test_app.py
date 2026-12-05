import io
import json
import queue
import shutil
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

import app.server as server
import run_design
import run_eval
from app.leaderboard import leaderboard
from app.server import submit_grade
from realdata.screens import FEEDBACK, SCREENS, VIEWPORTS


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
