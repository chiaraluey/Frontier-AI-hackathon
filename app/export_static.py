#!/usr/bin/env python3
"""Export the read-only viewer and its API responses to a static site."""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import server  # noqa: E402
from app.make_sim_manifest import sim_designs  # noqa: E402
from physical import make_page  # noqa: E402


def asset_path(output_dir, route, params, extension):
    values = [quote(str(value), safe="") for value in params]
    base = Path(output_dir) / "api" / route
    if values:
        return base.joinpath(*values[:-1], values[-1] + "." + extension)
    return Path(output_dir) / "api" / f"{route}.{extension}"


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


def export_static(results_dir=None, output_dir=None):
    original_results = server.RESULTS
    if results_dir is not None:
        server.RESULTS = Path(results_dir).expanduser()
    target = Path(output_dir or ROOT / "site").expanduser()
    if not target.is_absolute():
        target = ROOT / target
    try:
        target.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".site-build-", dir=target) as staging:
            output = Path(staging)
            _build_site(output)
            stale = list(_stale_api_paths(target / "api", output / "api"))
            for path in output.rglob("*"):
                if not path.is_dir():
                    destination = target / path.relative_to(output)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    path.replace(destination)
            for path in stale:
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
                else:
                    path.unlink()
    finally:
        server.RESULTS = original_results
    return target


def _stale_api_paths(current, staged):
    if current.is_dir():
        for path in current.iterdir():
            replacement = staged / path.name
            if not replacement.exists():
                yield path
            elif path.is_dir() and replacement.is_dir() and not path.is_symlink():
                yield from _stale_api_paths(path, replacement)


def _build_site(output):
    (output / "physical.html").write_text(make_page.build_page())
    for name in ("index.html", "viewer.html"):
        page = (Path(server.__file__).parent / name).read_text()
        head = re.search(r"<head(?:\s[^>]*)?>", page, re.IGNORECASE)
        if not head:
            raise ValueError(f"app/{name} has no head element")
        page = page[:head.end()] + "<script>window.STATIC=true</script>" + page[head.end():]
        (output / name).write_text(page)
    _write_json(output / "bestofn.json", server.bestofn_summaries())
    physical = server.physical_data()
    _write_json(output / "physical.json", physical)
    (output / "physical").mkdir(exist_ok=True)
    for name in physical["images"]:
        shutil.copyfile(server.PHYSICAL / "reference" / name, output / "physical" / name)
    for m in physical["models"]:
        for x in m["samples"]:
            if x["heatmap"]:
                (output / "physical" / "m" / x["heatmap"]).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(server.PHYSICAL / x["heatmap"], output / "physical" / "m" / x["heatmap"])
    if physical["crosscheck"] and physical["crosscheck"]["image"]:
        (output / "crosscheck").mkdir(exist_ok=True)
        shutil.copyfile(server.PHYSICAL / "crosscheck" / "fea_stress.png", output / "crosscheck" / "fea_stress.png")
    assets = Path(server.__file__).parent / "assets"
    if assets.exists():
        shutil.copytree(assets, output / "assets", dirs_exist_ok=True)
    _write_json(output / "sim_designs.json", sim_designs(server.PHYSICAL))
    for name in ("validity.html", "validity.json", "simulator.html"):
        source = Path(server.__file__).parent / name
        if not source.exists():
            raise RuntimeError(f"missing app/{name}; run app/make_validity.py")
        shutil.copyfile(source, output / name)

    metadata = server.metadata()
    metadata["designs"] = [design for design in metadata["designs"] if design["kind"] != "pasted"]
    _write_json(asset_path(output, "meta", [], "json"), metadata)
    _write_json(asset_path(output, "leaderboard", [], "json"), server.leaderboard(server.RESULTS))
    for design in metadata["designs"]:
        design_id = design["id"]
        for round_data in design["rounds"]:
            round_number = round_data["round"]
            result = server.result_data(design_id, round_number)
            if result is None:
                raise RuntimeError(f"missing result for {design_id} round {round_number}")
            _write_json(asset_path(output, "result", [design_id, round_number], "json"), result)
            for dataset in metadata["datasets"]:
                page = server.page_data(design_id, round_number, dataset)
                if page is None:
                    raise RuntimeError(f"missing page for {design_id} round {round_number} dataset {dataset}")
                path = asset_path(output, "page", [design_id, round_number, dataset], "html")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(page)
    (output / "vercel.json").write_text(json.dumps({
        "headers": [{
            "source": "/api/page/(.*)",
            "headers": [{
                "key": "Content-Security-Policy",
                "value": "sandbox allow-scripts",
            }],
        }],
    }))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, help="results/design directory (defaults to RESULTS_DIR or repo results)")
    parser.add_argument("--out", type=Path, default=ROOT / "site")
    args = parser.parse_args()
    output = export_static(args.results, args.out)
    print(f"Exported static Crash Test site to {output}")


if __name__ == "__main__":
    main()
