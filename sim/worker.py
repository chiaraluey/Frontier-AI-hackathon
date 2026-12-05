"""Isolated-process driver for the model's standard-library-free Python step."""
import ast
import builtins
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace


MATH = SimpleNamespace(**{name: getattr(math, name) for name in
                         ("ceil", "floor", "sqrt", "hypot", "copysign", "isfinite", "inf", "nan")})
SAFE_BUILTINS = {name: getattr(builtins, name) for name in (
    "abs", "all", "any", "bool", "dict", "enumerate", "float", "int", "len", "list",
    "max", "min", "range", "reversed", "round", "sorted", "sum", "tuple", "zip",
)}


def compile_step(script):
    tree = ast.parse(script)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.ClassDef, ast.Global, ast.Nonlocal)):
            raise ValueError("imports, classes and shared state are not supported")
        if isinstance(node, ast.Attribute):
            math_call = isinstance(node.value, ast.Name) and node.value.id == "math" and hasattr(MATH, node.attr)
            if not isinstance(node.ctx, ast.Load) or (
                not math_call and node.attr not in ("get", "copy", "append", "items", "keys", "values")
            ):
                raise ValueError("unsupported attribute: " + node.attr)
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            raise ValueError("dunder names are not supported")
    return compile(tree, "<model step>", "exec")


def run_case(code, case):
    namespace = {"__builtins__": SAFE_BUILTINS.copy(), "math": MATH}
    exec(code, namespace)
    step = namespace["step"]
    state = case["start"]
    trajectory = []
    for dt, vx, jump in case["frames"]:
        world = case["world"]
        try:
            state = step(state.copy(), {"vx": vx, "jump": jump}, dt,
                         {**world, "solids": tuple(tuple(rect) for rect in world["solids"])})
        except Exception:
            break
        if type(state) is not dict:
            break
        state = {key: state.get(key) for key in ("x", "y", "vx", "vy", "grounded")}
        if (type(state["grounded"]) is not bool
                or not all(type(state[k]) in (int, float) and abs(state[k]) <= 1e9
                           for k in ("x", "y", "vx", "vy"))):
            break
        trajectory.append(state)
    return trajectory


def main():
    code = compile_step(Path(sys.argv[1]).read_text())
    replays = []
    for case in json.load(sys.stdin):
        try:
            replays.append(run_case(code, case))
        except Exception:
            replays.append([])
    json.dump(replays, sys.stdout)


if __name__ == "__main__":
    main()
