"""Build app/physical.html (Margin Physical) from files that exist under results/physical/."""
import base64, html, json, os, re
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys; sys.path.insert(0, ROOT)
from physical.checker import BRIEF, CASES
from physical.model_results import evaluated_cases, read_samples, rejection_reasons, summarize

def img(path):
    return "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode() if os.path.exists(path) else ""

def table(r):
    rows = "".join(
        f"<tr><td>{html.escape(c['label'])}{' <span class=mono>(seen)</span>' if c['seen'] else ''}</td>"
        f"<td>{c.get('method','beam').upper()}</td><td>{c['min_sf']} · {c.get('beam_sf')}</td><td>{c['tip_deflection_mm']} / {c['deflection_limit_mm']:.0f} · {c.get('beam_deflection_mm')}</td>"
        f"<td class={'ok' if c['pass'] else 'bad'}>{'pass' if c['pass'] else 'FAIL'}</td></tr>" for c in r["cases"])
    return ("<table><tr><th>Load case</th><th>Method</th><th>SF (need 2) · beam check</th><th>Tip deflection mm / limit · beam check</th><th></th></tr>"
            + rows + "</table>")

def card(title, r, png):
    facts = (f"survival <b>{r['survival']:.0%}</b> · nominal {'pass' if r['nominal_pass'] else 'FAIL'} · "
             f"{r.get('mass_g','?')} g · ${r.get('cost_usd','?')} PLA · ~{r.get('print_time_h','?')} h print · "
             f"min feature {r.get('min_feature_mm','?')} mm · bbox {r.get('bbox_mm','?')} mm")
    im = f"<img src='{img(png)}' alt='{html.escape(title)} render'>" if os.path.exists(png) else ""
    return f"<div class=card><div class=phead><span class=t>{html.escape(title)}</span></div><div class=pb><p class=lead>{facts}</p>{im}{table(r) if r.get('cases') else '<p>'+html.escape('; '.join(r.get('errors',[])))+'</p>'}</div></div>"


def model_cards(out):
    cards = []
    for folder in sorted(Path(out).glob("*")):
        if not folder.is_dir() or folder.name in {"reference", "suite"}:
            continue
        samples = read_samples(folder)
        if not samples:
            legacy = folder / "result.json"
            if legacy.is_file():
                result = json.loads(legacy.read_text())
                cases = evaluated_cases(result)
                if not cases:
                    result["errors"] = ["Not run · " + "; ".join(rejection_reasons(result))]
                result["cases"] = cases
                cards.append(card(f"Model: {result.get('model', folder.name)}", result, folder / "part.png"))
            continue
        summary_path = folder / "summary.json"
        saved = json.loads(summary_path.read_text()) if summary_path.is_file() else {}
        model = html.escape(saved.get("model") or samples[0][2].get("model", folder.name))
        summary = summarize(model, samples)
        rejected = {row["sample"]: row["reasons"] for row in summary["rejected_samples"]}
        rows = []
        for (number, sample_folder, _), row in zip(samples, summary["samples"]):
            failed = ", ".join(html.escape(case_id) for case_id in row["failed_cases"])
            if number in rejected:
                failed = "Not run · " + html.escape("; ".join(rejected[number]))
            render = img(sample_folder / "part.png")
            part = f"<img loading='lazy' src='{render}' alt='{model} sample {number} bracket render'>" if render else "—"
            rows.append(f"<tr><th scope='row'>Sample {number}</th><td>{row['survival']:.1%}</td>"
                        f"<td>{failed or 'None'}</td><td>{part}</td></tr>")
        cards.append(
            f"<div class=card><div class=phead><span class=t>{model}</span></div>"
            f"<div class=pb><p class=lead><b>{summary['mean']:.1%}</b> mean survival · {summary['n']} samples</p>"
            "<table class=model-samples><thead><tr><th>Sample</th><th>Survival</th><th>Load failures / rejection reason</th>"
            f"<th>Part render</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></div>"
        )
    return cards


def suite_section(out):
    manifest = os.path.join(out, "suite.json")
    if not os.path.exists(manifest):
        return ""
    data = json.load(open(manifest))
    counts = data["counts"]
    blocks = []
    for task, info in data["tasks"].items():
        if task == "shelf_bracket":
            continue
        refs = {}
        for name, paths in info["references"].items():
            path = os.path.join(out, paths["result"])
            if os.path.exists(path):
                refs[name] = (json.load(open(path)), paths["artifacts"])
        names = list(refs)
        heading = "".join(f"<th>{name} · {refs[name][0]['survival']:.0%} survival</th>" for name in names)
        rows, plots = [], []
        for i, case in enumerate(info["cases"]):
            cid = case["id"]
            cells = []
            for name in names:
                r = next(c for c in refs[name][0]["cases"] if c["id"] == cid)
                failures = ", ".join(k.replace("_", " ") for k, ok in r["checks"].items() if not ok)
                cell = "pass" if r["pass"] else "FAIL · " + (failures or r.get("error", "unavailable"))
                cells.append(f"<td class={'ok' if r['pass'] else 'bad'}>{html.escape(cell)}</td>")
            rows.append(f"<tr><td>{cid.replace('_', ' ')}{' (seen)' if i == 0 else ''}</td>{''.join(cells)}</tr>")
            for name in names:
                path = refs[name][1].get(cid) or (refs[name][1].get("support") if i == 0 else None)
                if path and (src := img(os.path.join(out, path))):
                    plots.append(f"<img loading='lazy' src='{src}' alt='{task} {name} {cid} simulation plot'>")
        title = task.replace("_", " ").title()
        blocks.append(f"<div class=card><div class=phead><span class=t>{title}</span></div><div class=pb>"
                      f"<p class=lead>{html.escape(info['brief'])}</p><table><tr><th>Load case</th>{heading}</tr>"
                      f"{''.join(rows)}</table><details><summary>View stress maps and stability diagrams</summary>"
                      f"<div class=femgrid>{''.join(plots)}</div></details></div></div>")
    summary = f"{counts['tasks']} tasks · {counts['load_cases']} load cases ({counts['held_out_cases']} held out) · {counts['rules']} rules"
    return (f"<div class=col id=suite><p class=q>Simulation suite</p><p class=lead>{summary}</p>"
            "<p class=lead>Stress maps show overload in red. A case can still fail without red if it pulls an anchor out, buckles, or deflects too far. "
            "Phone stand diagrams instead show the support polygon, center of mass, and the floor reaction under a tap.</p>"
            f"</div><div class=panel>{''.join(blocks)}</div>")


def validation_table(path, probe):
    if not os.path.exists(path):
        return ""
    rows = json.load(open(path))
    return (f"<table><tr><th>Grid h mm</th><th>Elements</th><th>δ FEM / theory mm</th><th>δ error</th>"
            f"<th>σ FEM / theory MPa ({probe})</th><th>σ error</th></tr>"
            + "".join(f"<tr><td>{r['h_mm']}</td><td>{r['elements']}</td><td>{r['delta_fem']} / {r['delta_theory']}</td><td>{r['delta_err']:+.1%}</td>"
                      f"<td>{r['sigma_fem']} / {r['sigma_theory']}</td><td>{r['sigma_err']:+.1%}</td></tr>" for r in rows) + "</table>")


def main():
    index = open(os.path.join(ROOT, "app", "archive", "crm.html")).read()
    style = re.search(r"<style>.*?</style>", index, re.S).group(0)
    out = os.path.join(ROOT, "results", "physical")
    ref = os.path.join(out, "reference")
    cards = [card(f"Reference: {n}", json.load(open(os.path.join(ref, f"{n}.json"))), os.path.join(ref, f"{n}.png"))
             for n in ("robust", "fragile") if os.path.exists(os.path.join(ref, f"{n}.json"))]
    mcards = model_cards(out)
    fem_list = []
    for c in CASES:
        if c["mult"] and not c["side"]:
            for n in ("robust", "fragile"):
                f = os.path.join(ref, n + "_fem_" + c["id"] + ".png")
                if os.path.exists(f):
                    fem_list.append("<div><img src='" + img(f) + "' alt='" + n + " " + c["id"] + "'></div>")
    fem_imgs = "".join(fem_list)
    vtable = validation_table(os.path.join(ref, "fem_validation.json"), "x=20")
    simple = validation_table(os.path.join(ref, "simply_supported_validation.json"), "midspan")
    mhtml = "".join(mcards) or "<p class=lead>No model runs saved yet. Run <code>python bracket_eval.py --model M --base-url URL</code>; results appear here.</p>"
    cases = "".join(f"<li>{html.escape(c['label'])}</li>" for c in CASES if not c["seen"])
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Margin Physical | Physics simulation benchmarks</title>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif&family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
{style}
<style>.card{{border-top:1px solid var(--rule)}}.pb{{padding:14px 16px}}.pb img{{width:100%;border:1px solid var(--rule);margin:10px 0}}.femgrid{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}.femgrid img{{margin:0}}
table{{width:100%;border-collapse:collapse;font-size:13.5px}}td,th{{border-bottom:1px solid var(--rule);padding:6px 8px;text-align:left}}
th{{font:11px var(--mono);letter-spacing:.06em;text-transform:uppercase;color:var(--mute)}}td.ok{{color:var(--green);font-weight:600}}td.bad{{color:var(--red);font-weight:600}}
pre{{background:var(--panel);border:1px solid var(--rule);padding:12px;font:12.5px/1.6 var(--mono);white-space:pre-wrap}}
.pb{{overflow-x:auto}}.model-samples img{{width:160px;max-width:100%;margin:0}}.nav nav a[href^="#"]{{display:inline!important}}</style></head><body>
<div class="nav"><a class="logo" href="index.html">MARGIN</a><nav><a href="#suite">Suite</a><a href="#validation">Validation</a><a href="#model-runs">Model Runs</a><a href="#method">Method</a><a href="https://github.com/chiaraluey/Frontier-AI-hackathon">GitHub ↗</a></nav></div>
<div class="frame"><div class="crumbs"><span>Margin Physical</span><span>Physics benchmark</span></div><div class="wrap"><div class="col">
<div class="hero"><div class="mono">Margin Physical</div><div class="badge"><i></i>Deterministic physics checker</div>
<h1>Does an AI design survive outside the brief?</h1>
<p class="lead">A simulator can look right while a character clips through a wall. A CAD design can look right while it buckles, tips, or pulls out of its anchors. Margin Physical holds the design fixed, changes the load, and checks the physics. Survival is the share of unseen conditions that pass every check.</p></div></div>
{suite_section(out)}
<div class="col"><p class="q">Shelf bracket: the original test</p><p class="lead">{html.escape(BRIEF['text'])}</p>
<h3>Unseen shelf-bracket load cases</h3><ul class="lead">{cases}</ul></div>
<div class="col"><p class="q">Simulation: 2D plane-stress FEM</p><p class="lead">Each in-plane load case is solved with a linear-elastic finite-element model of the actual profile (constant-strain triangles, wall edge fixed, load at the shelf). Colour = von Mises stress; red = above the allowable (yield / 2). Left: robust, right: fragile.</p></div>
<div class="pb femgrid">{fem_imgs}</div>
<div class="col" id="validation"><p class="q">Does the simulation work?</p><p class="lead">The same solver on a plain rectangular cantilever (200 × 45 × 2.5 mm, 49 N at the tip) against beam theory δ = FL³/3EI and σ = 6F(L−x)/(bh²), at three mesh sizes. The 2D model includes shear deformation and local effects at the load that the beam formula does not capture.</p></div>
<div class="pb">{vtable}</div>
<div class="col"><h3>Second validation: simply supported beam</h3><p class="lead">A 200 × 24 × 10 mm beam on a pin and roller carries 0.3 N/mm uniformly along the top. At midspan, beam theory predicts δ = 5qL⁴/(384EI) and σ = (qL²/8)c/I.</p></div>
<div class="pb">{simple}</div>
<div class="panel">{''.join(cards)}</div>
<div id="model-runs"><div class="col"><p class="q">Model runs</p><p class="lead">Saved shelf-bracket grades. Survival is measured across five held-out load cases; the nominal case is listed if it failed but does not count toward survival.</p></div><div class="panel">{mhtml}</div></div>
<div class="col" id="method"><p class="q">Formulas (all in physical/checker.py)</p><pre>Geometry: extruded side profile PROFILE (x,z) mm × WIDTH mm, printed flat (layers stack along y).
Valid/watertight: simple polygon (no self-intersections), area > 0, WIDTH > 0.
Volume V = |area| · WIDTH;  mass = V · 1.24 g/cm³;  cost = mass · $0.025/g;  print time = V / 8 mm³/s.
Build volume: sorted bbox ≤ sorted (220, 220, 250) mm. Must touch the wall (x = 0) and shelf seat (z = 0).
Min feature: shortest material interval over x- and z-cuts every 0.5 mm, and WIDTH; need ≥ 1.2 mm.
Sections every 1 mm from the wall to the 200 mm tip, measured from the planar cut of the solid:
  I = Σ w h_i³/12,  c = max h_i/2  (forked prongs not composite),  I_z = Σ h w³/12,  c_z = w/2.
Bending: M(x) = F · (a − x),  σ = M c / I,  SF = σ_yield / σ_max, need ≥ 2.  σ_yield = 50 MPa.
Sideways tug (stress across layers): σ_yield × 0.5 layer knockdown.
Tip deflection (unit-load method): δ = ∫ M(x)(L − x) / (E I(x)) dx  (= F L³ / 3EI for a uniform beam),
  E = 3.5 GPa, need δ ≤ L/100 = 2 mm.
40 °C ambient: E and σ_yield × 0.6.
FEM (verdict for in-plane loads; physical/fem.py): plane stress, CST triangles on a 1.5 mm grid.
  Cells cut by the profile boundary are discarded. Thickness t = WIDTH, E = 3.5 GPa, ν = 0.35.
  D = E/(1−ν²)[[1,ν,0],[ν,1,0],[0,0,(1−ν)/2]], K_e = t·A·BᵀDB, sparse solve K u = f.
  Wall nodes fixed; tip load interpolated onto the shelf seat at x = 200 mm, mid load over 10 mm of the seat.
  von Mises = √(σx² − σxσz + σz² + 3τ²); peak excludes the 2 clamp columns and 2-cell neighborhood of the tip point load (singularities).
  SF = σ_yield / peak; δ = interpolated vertical displacement of the shelf seat at x = 200 mm.
  Sideways tug stays beam theory (out of plane).
Wall hook: top anchor tension = F_out + F_down·60/d, where d = wall pad height − 10 mm. Anchor SF ≥ 2.
Phone stand: combined COM is mass-weighted; a tap shifts the floor reaction by Fh/(mg). Both must remain in the support polygon.
Truss bridge: K_e = (EA/L)bᵀb, σ = |N|/A; require compression reserve P_cr/|N| ≥ 2 for P_cr = π²EI/(KL)², K=1.
Hook/truss: E and yield ×0.6 at 40 °C, ×0.25 at 60 °C; across-layer yield ×0.5. Alternating stress amplitude ≤0.3 × effective yield.
Print screens: hook web ≥1.2 mm, hook notch opening &gt;60°, stand down-facing overhang ≤45° from vertical.</pre></div>
</div></div></body></html>"""
    open(os.path.join(ROOT, "app", "physical.html"), "w").write(page)
    print("wrote app/physical.html", len(cards), "reference,", len(mcards), "model")

if __name__ == "__main__":
    main()
