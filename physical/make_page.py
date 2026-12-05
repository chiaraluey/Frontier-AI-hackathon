"""Build app/physical.html (Margin Physical) from files that exist under results/physical/."""
import base64, glob, html, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys; sys.path.insert(0, ROOT)
from physical.checker import BRIEF, CASES

def img(path):
    return "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode() if os.path.exists(path) else ""

def table(r):
    rows = "".join(
        f"<tr><td>{html.escape(c['label'])}{' <span class=mono>(seen)</span>' if c['seen'] else ''}</td>"
        f"<td>{c['min_sf']}</td><td>{c['tip_deflection_mm']} / {c['deflection_limit_mm']:.0f}</td>"
        f"<td class={'ok' if c['pass'] else 'bad'}>{'pass' if c['pass'] else 'FAIL'}</td></tr>" for c in r["cases"])
    return ("<table><tr><th>Load case</th><th>Min SF (need 2)</th><th>Tip deflection mm / limit</th><th></th></tr>"
            + rows + "</table>")

def card(title, r, png):
    facts = (f"survival <b>{r['survival']:.0%}</b> · nominal {'pass' if r['nominal_pass'] else 'FAIL'} · "
             f"{r.get('mass_g','?')} g · ${r.get('cost_usd','?')} PLA · ~{r.get('print_time_h','?')} h print · "
             f"min feature {r.get('min_feature_mm','?')} mm · bbox {r.get('bbox_mm','?')} mm")
    im = f"<img src='{img(png)}' alt='{html.escape(title)} render'>" if os.path.exists(png) else ""
    return f"<div class=card><div class=phead><span class=t>{html.escape(title)}</span></div><div class=pb><p class=lead>{facts}</p>{im}{table(r) if r.get('cases') else '<p>'+html.escape('; '.join(r.get('errors',[])))+'</p>'}</div></div>"

def main():
    index = open(os.path.join(ROOT, "app", "index.html")).read()
    style = re.search(r"<style>.*?</style>", index, re.S).group(0)
    ref = os.path.join(ROOT, "results", "physical", "reference")
    cards = [card(f"Reference: {n}", json.load(open(os.path.join(ref, f"{n}.json"))), os.path.join(ref, f"{n}.png"))
             for n in ("robust", "fragile") if os.path.exists(os.path.join(ref, f"{n}.json"))]
    models = sorted(p for p in glob.glob(os.path.join(ROOT, "results", "physical", "*", "result.json")) if "/reference/" not in p)
    mcards = [card(f"Model: {json.load(open(p)).get('model', os.path.basename(os.path.dirname(p)))}", json.load(open(p)),
                   os.path.join(os.path.dirname(p), "part.png")) for p in models]
    mhtml = "".join(mcards) or "<p class=lead>No model runs saved yet. Run <code>python bracket_eval.py --model M --base-url URL</code>; results appear here.</p>"
    cases = "".join(f"<li>{html.escape(c['label'])}</li>" for c in CASES if not c["seen"])
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Margin Physical: why do AI CAD designs fall apart?</title>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif&family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
{style}
<style>.card{{border-top:1px solid var(--rule)}}.pb{{padding:14px 16px}}.pb img{{width:100%;border:1px solid var(--rule);margin:10px 0}}
table{{width:100%;border-collapse:collapse;font-size:13.5px}}td,th{{border-bottom:1px solid var(--rule);padding:6px 8px;text-align:left}}
th{{font:11px var(--mono);letter-spacing:.06em;text-transform:uppercase;color:var(--mute)}}td.ok{{color:var(--green);font-weight:600}}td.bad{{color:var(--red);font-weight:600}}
pre{{background:var(--panel);border:1px solid var(--rule);padding:12px;font:12.5px/1.6 var(--mono);white-space:pre-wrap}}</style></head><body>
<div class="nav"><a class="logo" href="index.html">MARGIN</a><nav><a href="index.html">Benchmark</a><a class="cur" href="#">Physical</a><a href="viewer.html">Viewer</a><a href="validity.html">Validity</a><a href="https://github.com/chiaraluey/Frontier-AI-hackathon">GitHub ↗</a></nav></div>
<div class="frame"><div class="crumbs"><span>Margin</span><span>Physical</span><span>PLA shelf bracket</span></div><div class="wrap"><div class="col">
<div class="hero"><div class="mono">Margin Physical</div><div class="badge"><i></i>Deterministic physics checker</div>
<h1>Does the AI's bracket hold when someone leans on it?</h1>
<p class="lead">The model writes a parametric script for a 3D-printed PLA wall shelf bracket from a tidy brief. The checker measures the solid itself and loads it with conditions the brief never mentioned. Survival = share of unseen cases that pass every check.</p>
<p class="q">The brief</p><p class="lead">{html.escape(BRIEF['text'])}</p>
<p class="q">Unseen load cases</p><ul class="lead">{cases}</ul></div></div>
<div class="panel">{''.join(cards)}</div>
<div class="col"><p class="q">Model runs</p></div><div class="panel">{mhtml}</div>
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
40 °C ambient: E and σ_yield × 0.6.</pre></div>
</div></div></body></html>"""
    open(os.path.join(ROOT, "app", "physical.html"), "w").write(page)
    print("wrote app/physical.html", len(cards), "reference,", len(mcards), "model")

if __name__ == "__main__":
    main()
