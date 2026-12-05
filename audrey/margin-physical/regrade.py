"""Re-grade every saved model design with the current checker and FEA, so all numbers come from one version.

  python regrade.py                 # every results/physical/<model>/script.py
  python regrade.py results/physical/some_model
"""
import json
import sys
from pathlib import Path

from run_physical import grade_script

ROOT = Path(__file__).resolve().parent


def run_dirs(args):
    if args:
        return [Path(a) for a in args]
    return sorted(p.parent for p in (ROOT / "results" / "physical").glob("*/script.py"))


def main():
    for d in run_dirs(sys.argv[1:]):
        old = json.loads((d / "result.json").read_text()) if (d / "result.json").exists() else {}
        name = old.get("model", d.name)
        res = grade_script((d / "script.py").read_text(), str(d), name)
        print(f"{name}: beam survival {res['survival']:.0%}, FEA survival {res.get('physics', {}).get('survival', 0):.0%}")


if __name__ == "__main__":
    main()
