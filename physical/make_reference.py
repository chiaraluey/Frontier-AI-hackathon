"""Grade the two reference designs and write results/physical/reference/{robust,fragile}.{json,stl,png}."""
import json, os, runpy, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from physical.checker import evaluate, CASES
from physical import fem
from physical.render import render, render_fem, write_stl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "physical", "reference")

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name in ("robust", "fragile"):
        d = runpy.run_path(os.path.join(ROOT, "physical", "designs", f"{name}.py"))
        r = evaluate(d["PROFILE"], d["WIDTH"])
        r["design"] = name
        r["profile"] = d["PROFILE"]; r["width"] = d["WIDTH"]
        json.dump(r, open(os.path.join(OUT, f"{name}.json"), "w"), indent=1)
        write_stl(d["PROFILE"], d["WIDTH"], os.path.join(OUT, f"{name}.stl"), name)
        render(d["PROFILE"], d["WIDTH"], r, os.path.join(OUT, f"{name}.png"), name)
        for c in CASES:
            if c["mult"] and not c["side"]:
                render_fem(d["PROFILE"], d["WIDTH"], c, os.path.join(OUT, f"{name}_fem_{c['id']}.png"), name)
        print(name, "survival", r["survival"], "nominal", r["nominal_pass"])
    rows = fem.cantilever_validation()
    json.dump(rows, open(os.path.join(OUT, "fem_validation.json"), "w"), indent=1)
    for r in rows:
        print(r)
    rows = fem.simply_supported_validation()
    json.dump(rows, open(os.path.join(OUT, "simply_supported_validation.json"), "w"), indent=1)
    for r in rows:
        print("simply supported:", r)
