#!/usr/bin/env python3
"""Margin Physical server, with compatibility routes for the historical design viewer.

  python app/server.py            # http://localhost:8765

The physical simulation benchmark is the home page.
"""
import json
import os
import queue
import re
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from realdata.grader import grade_page, inject, summarize  # noqa: E402
from realdata.screens import SCREENS, VIEWPORTS  # noqa: E402
from run_design import MEANING, SITUATION  # noqa: E402
from app.leaderboard import leaderboard  # noqa: E402
from physical import make_page  # noqa: E402

RESULTS = Path(os.environ.get("RESULTS_DIR", ROOT / "results" / "design")).expanduser()
DATA = SCREENS["pipeline"]["datasets"]()
LABELS = {"pipeline_robust": "Hand-made: robust", "pipeline_fragile": "Hand-made: fragile"}
JOBS = {}
JOB_LOCK = threading.Lock()
GRADE_QUEUE = queue.Queue(maxsize=5)
SAFE = re.compile(r"^[A-Za-z0-9_.\-]+$")


def designs():
    out = []
    for d in sorted(RESULTS.iterdir()) if RESULTS.exists() else []:
        rounds = []
        for f in sorted(d.glob("round_*.json"), key=lambda p: int(p.stem.split("_")[1])):
            r = summarize(json.loads(f.read_text())["cells"])
            rounds.append({"round": int(f.stem.split("_")[1]), "demo_clean": r["demo_clean"],
                           "survival": r["real_data_survival"], "problems": r["problems_remaining"],
                           "on_sample": r["problems_on_sample"], "caused": r["problems_caused_by_real_data"]})
        if rounds:
            kind = "reference" if d.name in LABELS else "pasted" if d.name.startswith("pipeline_pasted") else "model"
            label = LABELS.get(d.name, d.name.replace("pipeline_", "").replace("_", "/", 1))
            try:
                benchmark = json.loads((d / "summary.json").read_text())
                if benchmark.get("condition") not in (None, "reference"):
                    label = f'{benchmark["model"]} · {benchmark["condition"]} · run {benchmark["run"]}'
            except (OSError, ValueError, KeyError, TypeError):
                pass
            out.append({"id": d.name, "label": label,
                        "kind": kind, "rounds": rounds})
    order = {"model": 0, "pasted": 1, "reference": 2}
    return sorted(out, key=lambda x: (order[x["kind"]], x["label"]))


def bestofn_summaries():
    rows = []
    for f in sorted((ROOT / "results" / "bestofn").glob("*/summary.json")):
        s = json.loads(f.read_text())
        rows.append({k: v for k, v in s.items() if k != "samples"} | {"heldout_by_sample": [r["heldout"] for r in s["samples"]]})
    return rows


PHYSICAL = ROOT / "results" / "physical"


def crosscheck_data():
    """Beam checker vs 2D FEA crosscheck (Audrey Wan): totals from designs.json, family table from SUMMARY.md."""
    import statistics
    cc = PHYSICAL / "crosscheck"
    try:
        designs = [d for d in json.loads((cc / "designs.json").read_text()) if d.get("valid")]
        summary = (cc / "SUMMARY.md").read_text()
    except (OSError, ValueError):
        return None
    agree = lenient = strict = 0
    for d in designs:
        for case, beam in d["beam_cases"].items():
            if case == "tug" or case not in d["fea_cases"]:
                continue
            fea = d["fea_cases"][case]
            agree += beam == fea
            lenient += beam and not fea
            strict += fea and not beam
    lines = summary.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("| Family")), None)
    table = []
    if start is not None:
        for line in lines[start:]:
            if not line.startswith("|"):
                break
            if not set(line) <= set("|-: "):
                table.append([c.strip() for c in line.strip("|").split("|")])
    ratio = lambda d: (d.get("nominal") or {}).get("deflection_ratio_fea_over_checker") or 0
    if table:
        cols = {i: f for i, h in enumerate(table[0]) for pre, f in (
            ("Median FEA/beam tip deflection", ratio),
            ("Median beam SF / FEA SF", lambda d: d["nominal"]["checker_sf_nominal"] / d["nominal"]["fea_sf_nominal"]))
            if h.startswith(pre)}
        for row in table[1:]:
            fam = [d for d in designs if d["family"] == row[0] and d.get("nominal")]
            for i, f in cols.items():
                if fam:
                    row[i] = f"{statistics.median(f(d) for d in fam):.2f}x"
    worst = next((d for d in designs if d["design"] == "slotted_t6_w6"), None) or max(designs, key=ratio, default=None)
    example = None
    if worst:
        fam = [ratio(d) for d in designs if d["family"] == worst["family"] and ratio(d)]
        n = worst["nominal"]
        example = {"design": worst["design"], "family": worst["family"], "beam_mm": n["checker_tip_deflection_mm"],
                   "fea_mm": n["fea_tip_deflection_mm"], "family_median_ratio": statistics.median(fam) if fam else None,
                   "beam_sf": n.get("checker_sf_nominal"), "fea_sf": n.get("fea_sf_nominal")}
    return {"designs": len(designs), "verdicts": agree + lenient + strict, "agree": agree, "beam_pass_fea_fail": lenient,
            "fea_pass_beam_fail": strict, "table": table, "example": example,
            "image": "fea_stress.png" if (cc / "fea_stress.png").is_file() else None}


def physical_data():
    """Margin Physical: references, per-model rows and FEM validation, read from results/physical at call time."""
    import ast
    from types import SimpleNamespace
    # Read checker constants as literals so the page and export don't need the FEM stack (numpy/scipy).
    tree = ast.parse((ROOT / "physical" / "checker.py").read_text())
    checker = SimpleNamespace(**{n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
                                 if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                                 and n.targets[0].id.isupper()})
    ref = PHYSICAL / "reference"
    read = lambda f: json.loads(f.read_text()) if f.is_file() else None
    refs = {}
    for name in ("robust", "fragile"):
        r = read(ref / f"{name}.json")
        if r:
            refs[name] = {k: r.get(k) for k in ("survival", "nominal_pass", "mass_g", "cost_usd", "print_time_h", "min_feature_mm", "cases")}
    depth = checker.BRIEF.get("shelf_depth_mm", 200)

    def where(x):
        if x is None:
            return None
        return "wall root" if x < depth / 3 else "tip" if x > 2 * depth / 3 else "mid-span"

    def sample(r, folder, script=None):
        cases = [{k: c.get(k) for k in ("id", "pass", "min_sf", "critical_x_mm", "sf_ok", "deflection_ok", "geometry_ok", "tip_deflection_mm", "deflection_limit_mm")}
                 for c in r.get("cases") or [] if c.get("method") != "not run"] if r.get("valid") else []
        rejected = bool(r.get("valid")) and not cases
        for c in cases:
            c["where"] = (None if c["pass"] else "print/geometry" if c["geometry_ok"] is False
                          else where(c["critical_x_mm"]) if c["sf_ok"] is False else "tip (deflection)")
        fails = [c for c in cases if c["pass"] is False]
        worst = min(fails, key=lambda c: c["min_sf"] if c["min_sf"] is not None else 1e9) if fails else None
        heat = None
        if folder is not None and worst:
            f = folder / f"part_fem_{worst['id']}.png"
            heat = f.relative_to(PHYSICAL).as_posix() if f.is_file() else None
        if script is None and folder is not None and (folder / "script.py").is_file():
            script = (folder / "script.py").read_text()[:20000]
        import math
        profile = r.get("profile")
        try:
            if not all(math.isfinite(float(c)) for p in profile or [] for c in p):
                profile = None
        except (TypeError, ValueError):
            profile = None
        return {"valid": bool(r.get("valid")) and not rejected, "rejected": rejected, "sample": r.get("sample"),
                "errors": (r.get("errors") or ([] if not rejected else ["no load cases evaluated"]))[:3], "survival": r.get("survival") or 0.0,
                "nominal_pass": bool(r.get("nominal_pass")), "mass_g": r.get("mass_g"), "cost_usd": r.get("cost_usd"),
                "profile": profile, "cases": cases, "worst": worst and worst["id"], "heatmap": heat, "script": script,
                "tokens": r.get("tokens") or (r.get("usage") or {}).get("total_tokens"), "time_s": r.get("elapsed_s") or r.get("time_s"),
                "api_cost_usd": r.get("api_cost_usd"), "temperature": r.get("temperature")}

    def row(model, samples, summary=None, reference=False):
        s = summary or {}
        surv = [x["survival"] for x in samples]
        valid = [x for x in samples if x["valid"]]
        mean = lambda xs: round(sum(xs) / len(xs), 3) if xs else None
        tot = lambda k: sum(x[k] for x in samples) if samples and all(x[k] is not None for x in samples) else None
        return {"model": model, "reference": reference, "harness": s.get("harness") or ("hand-written" if reference else "bracket_eval.py"),
                "n": len(samples), "valid": len(valid), "survival": mean(surv), "survival_min": min(surv, default=None),
                "survival_max": max(surv, default=None), "nominal_pass": sum(x["nominal_pass"] for x in samples),
                "mass_g": mean([x["mass_g"] for x in valid if x["mass_g"] is not None]),
                "cost_usd": mean([x["cost_usd"] for x in valid if x["cost_usd"] is not None]),
                "tokens": s.get("tokens") or tot("tokens"), "time_s": s.get("time_s") or tot("time_s"),
                "run_cost_usd": s.get("run_cost_usd") or tot("api_cost_usd"), "samples": samples}

    for name in ("robust", "fragile"):
        r = read(ref / f"{name}.json")
        if r:
            src = ROOT / "physical" / "designs" / f"{name}.py"
            refs[name]["row"] = row(f"Hand-made: {name}", [sample(r, None, src.read_text() if src.is_file() else None)], reference=True)
    models = []
    for d in sorted(p for p in PHYSICAL.iterdir() if p.is_dir() and p.name not in ("reference", "crosscheck", "suite")) if PHYSICAL.exists() else []:
        files = sorted({*d.glob("result*.json"), *d.glob("*/result*.json")})
        samples = []
        for f in files:
            r = read(f)
            if isinstance(r, dict) and "cases" in r:
                samples.append((r.get("model"), sample(r, f.parent)))
        summary = read(d / "summary.json")
        why = {x.get("sample"): x.get("reasons") for x in (summary or {}).get("rejected_samples") or []}
        for _, x in samples:
            if x["rejected"] and why.get(x["sample"]):
                x["errors"] = why[x["sample"]][:3]
        if not samples and not summary:
            continue
        model = (summary or {}).get("model") or next((m for m, _ in samples if m), d.name)
        m = row(model, [x for _, x in samples], summary)
        if not samples and summary:
            m.update({k: summary.get(k) for k in ("n", "survival", "nominal_pass", "mass_g", "cost_usd") if summary.get(k) is not None})
        models.append(m)
    images = sorted(f.name for f in ref.glob("*_fem_*.png")) if ref.exists() else []
    crosscheck = crosscheck_data()
    return {"references": refs, "models": models, "validation": read(ref / "fem_validation.json") or [], "validation_ss": read(ref / "simply_supported_validation.json") or [],
            "images": images, "crosscheck": crosscheck, "cases": checker.CASES, "brief": checker.BRIEF,
            "constants": {"yield_mpa": checker.PLA_YIELD, "e_mpa": checker.PLA_E, "min_sf": checker.MIN_SF,
                          "min_feature_mm": checker.MIN_FEATURE, "hot_factor": checker.HOT_FACTOR,
                          "layer_knockdown": checker.LAYER_KNOCKDOWN, "build_mm": checker.BUILD, "fem_h_mm": checker.FEM_H}}


def metadata():
    return {"designs": designs(), "meaning": MEANING,
            "situation": {"sample": "the client's tidy sample", **SITUATION},
            "datasets": list(DATA), "devices": {k: v[0] for k, v in VIEWPORTS.items()}}


def result_data(design, round_number):
    d, r = str(design), str(round_number)
    if not SAFE.match(d) or not r.isdigit():
        return None
    path = RESULTS / d / f"round_{r}.json"
    return summarize(json.loads(path.read_text())["cells"]) if path.exists() else None


def page_data(design, round_number, dataset):
    d, r = str(design), str(round_number)
    if not SAFE.match(d) or not r.isdigit() or dataset not in DATA:
        return None
    path = RESULTS / d / f"round_{r}.html"
    return inject(path.read_text(), DATA[dataset]) if path.exists() else None


def submit_grade(html, jobs=None, jobs_queue=None):
    jobs = JOBS if jobs is None else jobs
    jobs_queue = GRADE_QUEUE if jobs_queue is None else jobs_queue
    job = f"pipeline_pasted_{uuid.uuid4().hex}"
    with JOB_LOCK:
        jobs_queue.put_nowait((job, html))
        jobs[job] = {"status": "queued", "id": job}
    return job


def grade_worker():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        while True:
            job, html = GRADE_QUEUE.get()
            with JOB_LOCK:
                JOBS[job] = {"status": "running", "id": job}
            try:
                result = grade_page(html, browser=browser)
                directory = RESULTS / job
                directory.mkdir(parents=True, exist_ok=True)
                (directory / "round_0.html").write_text(html)
                (directory / "round_0.json").write_text(json.dumps(result))
                with JOB_LOCK:
                    JOBS[job] = {"status": "done", "id": job}
            except Exception as error:
                with JOB_LOCK:
                    JOBS[job] = {"status": "error", "error": str(error)[:200]}
            finally:
                GRADE_QUEUE.task_done()
        browser.close()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype="application/json", code=200):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def path_for(self, q, ext):
        d, r = q.get("design", [""])[0], q.get("round", ["0"])[0]
        if not SAFE.match(d) or not r.isdigit():
            return None
        p = RESULTS / d / f"round_{r}.{ext}"
        return p if p.exists() else None

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            return self.send((Path(__file__).parent / "index.html").read_bytes(), "text/html")
        if u.path == "/physical.html":
            return self.send(make_page.build_page(), "text/html")
        if u.path.startswith("/assets/") and SAFE.match(u.path[8:].replace(".png", "")):
            f = Path(__file__).parent / "assets" / u.path[8:]
            return self.send(f.read_bytes(), "image/png") if f.exists() else self.send("not found", "text/plain", 404)
        if u.path == "/physical.json":
            return self.send(json.dumps(physical_data()))
        if u.path.startswith("/physical/m/") and u.path.endswith(".png"):
            f = (PHYSICAL / u.path[12:].lstrip("/")).resolve()
            ok = f.is_relative_to(PHYSICAL.resolve()) and f.name.startswith("part_fem_") and f.is_file()
            return self.send(f.read_bytes(), "image/png") if ok else self.send("not found", "text/plain", 404)
        if u.path.startswith("/physical/") and SAFE.match(u.path[10:]) and u.path.endswith(".png"):
            f = PHYSICAL / "reference" / u.path[10:]
            return self.send(f.read_bytes(), "image/png") if f.exists() else self.send("not found", "text/plain", 404)
        if u.path == "/crosscheck/fea_stress.png":
            f = PHYSICAL / "crosscheck" / "fea_stress.png"
            return self.send(f.read_bytes(), "image/png") if f.exists() else self.send("not found", "text/plain", 404)
        if u.path == "/viewer.html":
            return self.send((Path(__file__).parent / "viewer.html").read_bytes(), "text/html")
        if u.path == "/bestofn.json":
            return self.send(json.dumps(bestofn_summaries()))
        if u.path == "/sim_designs.json":
            from app.make_sim_manifest import sim_designs
            return self.send(json.dumps(sim_designs(PHYSICAL)))
        if u.path in ("/validity.html", "/validity.json", "/simulator.html", "/archive/crm.html"):
            f = Path(__file__).parent / u.path.lstrip("/")
            if f.exists():
                return self.send(f.read_bytes(), "text/html" if f.suffix == ".html" else "application/json")
        if u.path == "/api/meta":
            return self.send(json.dumps(metadata()))
        if u.path == "/api/leaderboard":
            return self.send(json.dumps(leaderboard(RESULTS)))
        if u.path == "/api/result":
            result = result_data(q.get("design", [""])[0], q.get("round", ["0"])[0])
            return self.send(json.dumps(result)) if result else self.send("{}", code=404)
        if u.path == "/api/page":
            page = page_data(q.get("design", [""])[0], q.get("round", ["0"])[0],
                             q.get("dataset", ["sample"])[0])
            if page is None:
                return self.send("not found", "text/plain", 404)
            return self.send(page, "text/html")
        if u.path == "/api/job":
            job = q.get("id", [""])[0]
            with JOB_LOCK:
                status = dict(JOBS.get(job, {"status": "unknown"}))
                if status.get("status") == "queued":
                    with GRADE_QUEUE.mutex:
                        status["position"] = next((i for i, queued in enumerate(GRADE_QUEUE.queue, 1)
                                                   if queued[0] == job), None)
            return self.send(json.dumps(status))
        self.send("not found", "text/plain", 404)

    def do_POST(self):
        if urlparse(self.path).path != "/api/grade":
            return self.send("not found", "text/plain", 404)
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 2_000_000:
            return self.send(json.dumps({"error": "send between 1 byte and 2 MB of HTML"}), code=400)
        html = self.rfile.read(n).decode("utf-8", "replace")
        try:
            job = submit_grade(html)
        except queue.Full:
            return self.send(json.dumps({"error": "The grading queue is full. Please try again shortly."}), code=429)
        self.send(json.dumps({"job": job}))


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    threading.Thread(target=grade_worker, daemon=True, name="playwright-grader").start()
    print(f"Crash Test on http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
