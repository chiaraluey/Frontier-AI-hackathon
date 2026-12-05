"""Margin Physical runner: ask a model for a bracket script, run it sandboxed, grade it, then let it revise.

  AI_GATEWAY_API_KEY=... python run_physical.py --model openai/gpt-5 --runs 3
  OPENAI_API_KEY=...     python run_physical.py --provider openai --model gpt-5 --condition blind

Each run writes results/physical/<model>__<condition>__run<k>/round_<i>/{script.py, result.json, part.stl, part.png}
and summary.json. The headline is real-world survival under the FEA re-check (physics.survival).
Between rounds the model gets client tickets for the FEEDBACK load cases only (condition tickets) or a generic
request to make the part sturdier (condition blind). HELDOUT cases never appear in any message.
"""
import argparse, json, os, re, subprocess, sys, tempfile, time
import urllib.error, urllib.request

from physical.checker import BRIEF, CASES, MIN_FEATURE, MIN_SF, evaluate
from physical.fea import fea_cases
from physical.render import render, write_stl

PROVIDERS = {"gateway": ("https://ai-gateway.vercel.sh/v1", "AI_GATEWAY_API_KEY"),
             "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY")}
FEEDBACK = ("lean2x", "hot40")
HELDOUT = ("lean4x", "mid2x", "tug")
LABEL = {c["id"]: c["label"] for c in CASES}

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


def chat(base, key, model, messages, temperature, retries=4):
    body = {"model": model, "messages": messages}
    if temperature is not None:
        body["temperature"] = temperature
    for attempt in range(retries):
        req = urllib.request.Request(base.rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.load(r)["choices"][0]["message"]["content"] or ""
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:500]
            if e.code == 400 and "temperature" in msg and "temperature" in body:
                body.pop("temperature")          # some reasoning models only accept the default
                continue
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(5 * 2 ** attempt)
                continue
            raise RuntimeError(f"HTTP {e.code}: {msg}")
    raise RuntimeError("no response")


def ask(model, base_url, key, temperature=0):
    return chat(base_url, key, model, [{"role": "user", "content": PROMPT}], temperature)


def extract(text):
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    return m[-1] if m else text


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


def split_survival(res, ids):
    cases = {c["id"]: c["pass"] for c in res.get("physics", {}).get("cases", [])}
    return round(sum(cases.get(i, False) for i in ids) / len(ids), 3)


def grade_script(script, outdir, name):
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, "script.py"), "w").write(script)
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
            res["physics"] = fea_cases(d["PROFILE"], d["WIDTH"], res)
            write_stl(d["PROFILE"], d["WIDTH"], os.path.join(outdir, "part.stl"), name)
            render(d["PROFILE"], d["WIDTH"], res, os.path.join(outdir, "part.png"), name)
    phys = res.get("physics", {})
    res["real_world_survival"] = phys.get("survival", 0.0)
    res["feedback_survival"] = split_survival(res, FEEDBACK)
    res["heldout_survival"] = split_survival(res, HELDOUT)
    res["model"] = name
    json.dump(res, open(os.path.join(outdir, "result.json"), "w"), indent=1)
    return res


def tickets(res):
    """Client complaints for the brief and FEEDBACK cases only, from the FEA verdicts. Never mentions HELDOUT."""
    if not res["valid"]:
        return ["The script did not produce a valid part: " + "; ".join(res["errors"])[:600]]
    out = []
    if not res["fits_build"]:
        out.append(f"The part does not fit the 220x220x250 mm printer (bounding box {res['bbox_mm']} mm).")
    if not res["thin_ok"]:
        out.append(f"Some walls are {res['min_feature_mm']} mm thick; the printer needs at least {MIN_FEATURE} mm.")
    if not res["reaches_tip"]:
        out.append("The bracket does not reach from the wall (x = 0) to the front of the 200 mm shelf.")
    if res["gap_at"]:
        out.append("The arm has gaps along its length; the shelf is unsupported there.")
    fea = {c["id"]: c for c in res["physics"]["cases"]}
    for cid in ("nominal",) + FEEDBACK:
        c = fea[cid]
        if c["pass"]:
            continue
        why = []
        if c["min_sf"] < MIN_SF:
            why.append(f"it is overstressed (safety factor {c['min_sf']}, we need {MIN_SF})")
        if c["tip_deflection_mm"] > BRIEF["shelf_depth_mm"] / 100:
            why.append(f"the shelf front sags {c['tip_deflection_mm']} mm (we need at most 2 mm)")
        out.append(f"{LABEL[cid]}: " + (" and ".join(why) or "it fails") + ".")
    return out


def revise_message(res, condition):
    if condition == "blind":
        return ("The client asks you to make the bracket sturdier for everyday real-world use. "
                "Return the complete revised script in one ```python block.")
    t = tickets(res)
    if not t:
        return None
    return ("The client tested your bracket and reports:\n- " + "\n- ".join(t) +
            "\nFix these. Return the complete revised script in one ```python block.")


def run(model, provider, condition, rounds, temperature, out_root, k):
    base, env = PROVIDERS[provider]
    key = os.environ.get(env)
    if not key:
        sys.exit(f"set {env}")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", model)
    rdir = os.path.join(out_root, f"{safe}__{condition}__run{k}")
    messages = [{"role": "user", "content": PROMPT}]
    rows = []
    for i in range(rounds + 1):
        text = chat(base, key, model, messages, temperature)
        messages.append({"role": "assistant", "content": text})
        res = grade_script(extract(text), os.path.join(rdir, f"round_{i}"), model)
        rows.append({"round": i, "valid": res["valid"], "nominal_pass": res.get("physics", {}).get("nominal_pass", False),
                     "beam_nominal_pass": res["nominal_pass"], "beam_survival": res["survival"],
                     "real_world_survival": res["real_world_survival"], "feedback_survival": res["feedback_survival"],
                     "heldout_survival": res["heldout_survival"], "mass_g": res.get("mass_g")})
        print(json.dumps({"run": k, **rows[-1]}), flush=True)
        if i == rounds:
            break
        msg = revise_message(res, condition)
        if msg is None:
            break
        messages.append({"role": "user", "content": msg})
    summary = {"model": model, "provider": provider, "condition": condition, "run": k, "temperature": temperature,
               "feedback_cases": FEEDBACK, "heldout_cases": HELDOUT, "rounds": rows,
               "first": rows[0], "final": rows[-1], "complete": True}
    json.dump(summary, open(os.path.join(rdir, "summary.json"), "w"), indent=1)
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--provider", choices=PROVIDERS, default="gateway")
    ap.add_argument("--condition", choices=("tickets", "blind"), default="tickets")
    ap.add_argument("--rounds", type=int, default=2, help="revisions after the first design")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--first-run", type=int, default=1)
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--out", default=os.path.join("results", "physical"))
    a = ap.parse_args()
    for k in range(a.first_run, a.first_run + a.runs):
        try:
            run(a.model, a.provider, a.condition, a.rounds, a.temperature, a.out, k)
        except Exception as e:  # keep going with the next run; the failed one has no summary.json
            print(json.dumps({"run": k, "error": str(e)[:500]}), flush=True)


if __name__ == "__main__":
    main()
