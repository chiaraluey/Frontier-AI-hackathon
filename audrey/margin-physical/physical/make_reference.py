"""Grade the two reference designs and write results/physical/reference/{robust,fragile}.{json,stl,png}."""
import json, os, runpy, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from physical.checker import evaluate
from physical.fea import fea_cases
from physical.render import render, write_stl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "physical", "reference")

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name in ("robust", "fragile"):
        d = runpy.run_path(os.path.join(ROOT, "physical", "designs", f"{name}.py"))
        r = evaluate(d["PROFILE"], d["WIDTH"])
        r["physics"] = fea_cases(d["PROFILE"], d["WIDTH"], r)
        r["design"] = name
        r["profile"] = d["PROFILE"]; r["width"] = d["WIDTH"]
        json.dump(r, open(os.path.join(OUT, f"{name}.json"), "w"), indent=1)
        write_stl(d["PROFILE"], d["WIDTH"], os.path.join(OUT, f"{name}.stl"), name)
        render(d["PROFILE"], d["WIDTH"], r, os.path.join(OUT, f"{name}.png"), name)
        print(name, "beam survival", r["survival"], "FEA survival", r["physics"]["survival"])
