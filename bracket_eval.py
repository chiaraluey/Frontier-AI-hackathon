"""Margin Physical runner: ask a model for a bracket script, run it sandboxed, grade it.

  OPENAI_API_KEY=... python bracket_eval.py --model M --base-url https://host/v1
Writes results/physical/<model>/sample_<n>/{result.json, part.stl, part.png, script.py}.
Updates results/physical/<model>/summary.json after each sample grade.
"""
import argparse, json, os, re, subprocess, sys, tempfile
import urllib.parse
import urllib.request
from pathlib import Path

from physical.checker import BRIEF, evaluate
from physical.model_results import SAMPLE_DIR, read_samples, summarize
from physical.render import render, write_stl

PROMPT = BRIEF["text"] + """

Write a self-contained Python 3 script (standard library only, no input, no file or network access)
that defines the bracket parametrically as an extruded side profile:
  PROFILE = [(x, z), ...]   # simple polygon in mm, x >= 0 out from the wall, top edge at z = 0
  WIDTH = ...               # extrusion thickness in mm (printed lying flat on this face)
Return only the script in one ```python block."""

RUNNER = r"""
import json, runpy, sys
d = runpy.run_path(sys.argv[1])
print("@@RESULT@@" + json.dumps({"PROFILE": [list(map(float, p)) for p in d["PROFILE"]], "WIDTH": float(d["WIDTH"])}))
"""


def ask(model, base_url, key, temperature=0):
    u = urllib.parse.urlparse(base_url)
    if u.scheme != "https" and u.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise SystemExit("refusing to send the API key over plain http to a remote host; use https")
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": PROMPT}],
                       "temperature": temperature}).encode()
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", body,
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            raise SystemExit("refusing to follow a redirect with the API key attached")
    with urllib.request.build_opener(NoRedirect).open(req, timeout=300) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def extract(text):
    m = re.search(r"```(?:python)?\n(.*?)```", text, re.S)
    return m.group(1) if m else text


def sample_output_dir(model, sample):
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", model)
    return os.path.join("results", "physical", safe, f"sample_{sample}")


def run_sandboxed(script, timeout=10):
    """Separate python -I process, empty env, temp cwd, wall-clock timeout. Not a security boundary."""
    with tempfile.TemporaryDirectory() as d:
        sp, rp = os.path.join(d, "design.py"), os.path.join(d, "runner.py")
        open(sp, "w").write(script); open(rp, "w").write(RUNNER)
        p = subprocess.run([sys.executable, "-I", rp, sp], cwd=d, env={}, capture_output=True, text=True, timeout=timeout)
    for line in p.stdout.splitlines():
        if line.startswith("@@RESULT@@"):
            return json.loads(line[len("@@RESULT@@"):]), None
    return None, (p.stderr or p.stdout)[-2000:]


def write_json_atomically(path, data, *, indent, end=""):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=f".{path.name}.", delete=False) as file:
        temp_path = Path(file.name)
        try:
            json.dump(data, file, indent=indent)
            file.write(end)
            file.close()
            os.replace(temp_path, path)
        finally:
            temp_path.unlink(missing_ok=True)


def grade_script(script, outdir, name, sample=None, temperature=None):
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, "script.py"), "w").write(script)
    for stale in ("part.stl", "part.png"):
        if os.path.exists(os.path.join(outdir, stale)):
            os.remove(os.path.join(outdir, stale))
    try:
        d, err = run_sandboxed(script)
    except subprocess.TimeoutExpired:
        d, err = None, "timeout"
    if d is None:
        res = {"valid": False, "errors": [f"script failed: {err}"], "survival": 0.0, "nominal_pass": False, "cases": []}
    else:
        res = evaluate(d["PROFILE"], d["WIDTH"])
        res["profile"], res["width"] = d["PROFILE"], d["WIDTH"]
        if res["valid"]:
            try:
                write_stl(d["PROFILE"], d["WIDTH"], os.path.join(outdir, "part.stl"), name)
                render(d["PROFILE"], d["WIDTH"], res, os.path.join(outdir, "part.png"), name)
            except Exception as e:
                res["export_error"] = repr(e)
    res["model"] = name
    if sample is not None:
        res["sample"] = sample
    if temperature is not None:
        res["temperature"] = temperature
    folder = Path(outdir)
    write_json_atomically(folder / "result.json", res, indent=1)
    if SAMPLE_DIR.fullmatch(folder.name):
        summary = summarize(name, read_samples(folder.parent))
        write_json_atomically(folder.parent / "summary.json", summary, indent=2, end="\n")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--sample", type=int, default=1)
    ap.add_argument("--temperature", type=float, default=0)
    a = ap.parse_args()
    if a.sample < 1:
        ap.error("--sample must be positive")
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        sys.exit("set OPENAI_API_KEY")
    text = ask(a.model, a.base_url, key, temperature=a.temperature)
    outdir = sample_output_dir(a.model, a.sample)
    res = grade_script(extract(text), outdir, a.model, sample=a.sample, temperature=a.temperature)
    print(json.dumps({k: res.get(k) for k in ("valid", "errors", "nominal_pass", "survival", "mass_g", "cost_usd")}))


if __name__ == "__main__":
    main()
