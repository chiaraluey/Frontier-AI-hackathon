"""Run Margin Sim against a model or a shipped reference stepper."""
import argparse
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

from sim.checker import evaluate, replay
from sim.scenarios import BRIEF, CASES


ROOT = Path(__file__).resolve().parent
PROMPT = BRIEF + """

Return only the Python code in one fenced block. Do not import: math (ceil, floor,
sqrt, hypot, copysign, isfinite, inf, nan) and basic numeric/container builtins
are provided. No I/O, classes or shared state."""


def ask(model, base_url, key):
    url = urllib.parse.urlparse(base_url)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise SystemExit("use an https base URL, e.g. https://host/v1")
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": PROMPT}],
                       "temperature": 0}).encode()
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", body,
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            raise SystemExit("refusing API redirect")

    with urllib.request.build_opener(NoRedirect).open(req, timeout=180) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def extract(text):
    block = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.S)
    return block.group(1) if block else text


def limit_worker_memory():
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    limit = min(n for n in (512 * 1024**2, soft, hard) if n != resource.RLIM_INFINITY)
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))


def model_replays(script, timeout=10):
    """Separate process, stripped environment and restricted Python; not a security sandbox."""
    cases = [dict(start=case.start, world=case.world, frames=case.frames) for case in CASES]
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "design.py"
        source.write_text(script)
        proc = subprocess.run([sys.executable, "-I", str(ROOT / "sim" / "worker.py"), str(source)],
                              cwd=work, env={}, input=json.dumps(cases), capture_output=True,
                              text=True, timeout=timeout, preexec_fn=limit_worker_memory)
    if proc.returncode:
        raise ValueError("model code could not be loaded by the worker")
    return json.loads(proc.stdout)


def model_directory(model):
    safe = urllib.parse.quote(model, safe="") or "%"
    if safe in (".", "..", "naive", "robust"):
        safe = f"%{ord(safe[0]):02X}{safe[1:]}"
    return ROOT / "results" / "sim" / safe


def save_result(result, outdir, model, reference=False):
    from sim.render import render

    result.update(model=model, reference=reference)
    outdir.mkdir(parents=True, exist_ok=True)
    render(result, outdir / "trajectory.png", model)
    for case in result["cases"]:
        del case["trajectory"]
    (outdir / "result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(f"{model}: nominal {'pass' if result['nominal_pass'] else 'FAIL'}, survival {result['survival']:.1%}")


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--model")
    mode.add_argument("--references", action="store_true")
    ap.add_argument("--base-url")
    args = ap.parse_args()
    if args.references:
        from sim import naive, robust

        for name, step in (("naive", naive.step), ("robust", robust.step)):
            save_result(evaluate(replay(step, case) for case in CASES),
                        ROOT / "results" / "sim" / name, name, reference=True)
        return
    if not args.base_url:
        ap.error("--model requires --base-url")
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        ap.error("set OPENAI_API_KEY")
    script = extract(ask(args.model, args.base_url, key))
    try:
        result = evaluate(model_replays(script))
    except (subprocess.TimeoutExpired, ValueError) as exc:
        result = evaluate([] for case in CASES)
        result["errors"] = ["model step timed out" if isinstance(exc, subprocess.TimeoutExpired) else str(exc)]
    save_result(result, model_directory(args.model), args.model)


if __name__ == "__main__":
    main()
