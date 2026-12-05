"""Build app/index.html (static, self-contained) from files under results/physical/.

  python app/make_page.py
"""
import base64, html, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from physical.checker import BRIEF, CASES
from app.leaderboard import leaderboard

RES = os.path.join(ROOT, "results", "physical")
REPO = "https://github.com/audreyywan/margin-physical"


def img(path, alt):
    if not os.path.exists(path):
        return ""
    data = base64.b64encode(open(path, "rb").read()).decode()
    return f"<img src='data:image/png;base64,{data}' alt='{html.escape(alt)}'>"


def pct(x):
    return f"{x:.0%}"


def case_table(r):
    fea = {c["id"]: c for c in r.get("physics", {}).get("cases", [])}
    rows = ""
    for c in r["cases"]:
        f = fea.get(c["id"], {})
        fsf = f.get("min_sf", "beam") if f else "–"
        fok = f.get("pass") if f else None
        rows += (f"<tr><td>{html.escape(c['label'])}{' <span class=mono>(seen)</span>' if c['seen'] else ''}</td>"
                 f"<td>{c['min_sf']}</td><td>{c['tip_deflection_mm']}</td>"
                 f"<td class={'ok' if c['pass'] else 'bad'}>{'pass' if c['pass'] else 'FAIL'}</td>"
                 f"<td>{fsf}</td><td>{f.get('tip_deflection_mm', '–')}</td>"
                 f"<td class={'ok' if fok else 'bad'}>{'pass' if fok else ('FAIL' if fok is False else '–')}</td></tr>")
    return ("<table><tr><th>Load case</th><th>Beam SF</th><th>Beam tip mm</th><th>Beam</th>"
            "<th>FEA SF</th><th>FEA tip mm</th><th>FEA</th></tr>" + rows + "</table>")


def card(title, r, png):
    phys = r.get("physics", {})
    facts = (f"beam survival <b>{pct(r['survival'])}</b> · FEA survival <b>{pct(phys.get('survival', 0))}</b> · "
             f"{r.get('mass_g', '?')} g · ${r.get('cost_usd', '?')} PLA · ~{r.get('print_time_h', '?')} h print · "
             f"min wall {r.get('min_feature_mm', '?')} mm")
    body = case_table(r) if r.get("cases") else "<p>" + html.escape("; ".join(r.get("errors", []))) + "</p>"
    return (f"<div class=card><div class=phead><span class=t>{html.escape(title)}</span></div>"
            f"<div class=pb><p class=lead>{facts}</p>{img(png, title + ' render')}{body}</div></div>")


def crosscheck():
    p = os.path.join(RES, "crosscheck", "designs.json")
    if not os.path.exists(p):
        return "<p class=lead>Run <code>python -m physical.crosscheck</code> to fill this section.</p>", ""
    v = [r for r in json.load(open(p)) if r["valid"]]
    inplane = ("nominal", "lean2x", "lean4x", "mid2x", "hot40")
    total = len(v) * len(inplane)
    agree = sum(r["beam_cases"][c] == r["fea_cases"][c] for r in v for c in inplane)
    lenient = sum(r["beam_cases"][c] and not r["fea_cases"][c] for r in v for c in inplane)
    fams = []
    for r in v:
        if r["family"] not in fams:
            fams.append(r["family"])
    med = lambda xs: sorted(xs)[len(xs) // 2]
    rows = ""
    for fam in fams:
        g = [r for r in v if r["family"] == fam]
        rows += (f"<tr><td>{html.escape(fam)}</td><td>{len(g)}</td>"
                 f"<td>{med([r['nominal']['deflection_ratio_fea_over_checker'] for r in g]):.2f}×</td>"
                 f"<td>{sum(r['beam_nominal_pass'] for r in g)} / {sum(r['fea_nominal_pass'] for r in g)}</td>"
                 f"<td>{sum(r['beam_survival'] == 1 for r in g)} / {sum(r['fea_survival'] == 1 for r in g)}</td></tr>")
    return (f"<p class=lead>{len(v)} parametric designs × {len(inplane)} in-plane load cases: beam theory and FEA agree on "
            f"<b>{agree} / {total}</b> verdicts. In <b>{lenient}</b> the beam checker passes a part FEA fails; "
            f"never the other way.</p>", (f"<div class=pb><table><tr><th>Family</th><th>Designs</th>"
            f"<th>FEA ÷ beam deflection (median)</th><th>Pass brief: beam / FEA</th><th>Survive all: beam / FEA</th></tr>"
            f"{rows}</table>{img(os.path.join(RES, 'crosscheck', 'fea_stress.png'), 'FEA stress maps')}</div>"))


def models():
    rows = leaderboard()
    if not rows:
        return ("<p class=lead>No model runs saved yet. Run <code>python run_physical.py --model M --runs 3</code>; "
                "results appear here.</p>")
    body = "".join(f"<tr><td>{html.escape(r['model'])}</td><td>{r['condition']}</td><td>{r['runs']}</td>"
                   f"<td>{pct(r['first_nominal_pass'])}</td><td>{pct(r['first_beam_survival'])}</td>"
                   f"<td>{pct(r['first_survival'])} → {pct(r['final_survival'])}</td><td>{pct(r['final_heldout'])}</td>"
                   f"<td>{r['first_mass_g']:.0f}</td></tr>" for r in rows)
    return ("<div class=pb><table><tr><th>Model</th><th>Condition</th><th>Runs</th><th>First design passes brief (FEA)</th>"
            "<th>First design, beam survival</th><th>Real-world survival (FEA), first → final</th>"
            f"<th>Final held-out</th><th>First mass g</th></tr>{body}</table></div>")


def main():
    style = open(os.path.join(ROOT, "app", "style.css")).read()
    refs = []
    for n in ("robust", "fragile"):
        p = os.path.join(RES, "reference", f"{n}.json")
        if os.path.exists(p):
            refs.append(card(f"Reference: {n}", json.load(open(p)), os.path.join(RES, "reference", f"{n}.png")))
    xlead, xpanel = crosscheck()
    cases = "".join(f"<li>{html.escape(c['label'])}</li>" for c in CASES if not c["seen"])
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Margin Physical: does AI-written CAD hold up in a real room?</title>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif&family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>{style}
.card{{border-top:1px solid var(--rule)}}.pb{{padding:14px 16px}}.pb img{{width:100%;border:1px solid var(--rule);margin:10px 0}}
table{{width:100%;border-collapse:collapse;font-size:13.5px}}td,th{{border-bottom:1px solid var(--rule);padding:6px 8px;text-align:left}}
th{{font:11px var(--mono);letter-spacing:.06em;text-transform:uppercase;color:var(--mute)}}td.ok{{color:var(--green);font-weight:600}}td.bad{{color:var(--red);font-weight:600}}
pre{{background:var(--panel);border:1px solid var(--rule);padding:12px;font:12.5px/1.6 var(--mono);white-space:pre-wrap}}
@media (max-width:860px){{.wrap{{margin:0;border:0}}.pb{{overflow-x:auto}}h1{{font-size:40px}}}}</style></head><body>
<div class="nav"><a class="logo" href="#">MARGIN PHYSICAL</a><nav><a class="cur" href="#">Benchmark</a><a href="#crosscheck">Physics check</a><a href="#models">Models</a><a href="#method">Method</a><a href="{REPO}">GitHub ↗</a></nav></div>
<div class="frame"><div class="crumbs"><span>Margin</span><span>Physical</span><span>PLA shelf bracket</span></div><div class="wrap"><div class="col">
<div class="hero"><div class="mono">Margin Physical</div><div class="badge"><i></i>Beam checker + 2D FEA</div>
<h1>Does the AI's bracket hold when someone leans on it?</h1>
<p class="lead">The model writes a parametric script for a 3D-printed PLA wall shelf bracket from a tidy brief. Code builds the solid and loads it with conditions the brief never mentioned. Real-world survival = share of unseen cases that pass the FEA re-check with safety factor ≥ 2 and tip deflection ≤ 2 mm.</p>
<p class="q">The brief</p><p class="lead">{html.escape(BRIEF['text'])}</p>
<p class="q">Unseen load cases</p><ul class="lead">{cases}</ul></div></div>
<div class="col"><p class="q">Reference designs</p></div><div class="panel">{''.join(refs)}</div>
<div class="col" id="crosscheck"><p class="q">Is the physics right? Beam theory vs FEA</p>{xlead}</div><div class="panel">{xpanel}</div>
<div class="col" id="models"><p class="q">Model runs</p></div><div class="panel">{models()}</div>
<div class="col" id="method"><p class="q">Formulas</p><pre>Geometry: extruded side profile PROFILE (x,z) mm × WIDTH mm, printed flat (layers stack along y).
Valid/watertight: simple polygon, area > 0, WIDTH > 0.   Build volume: sorted bbox ≤ sorted (220, 220, 250) mm.
Min wall: shortest material interval over x- and z-cuts every 0.5 mm, and WIDTH; need ≥ 1.2 mm.
Mass = |area| · WIDTH · 1.24 g/cm³;  cost = mass · $0.025/g;  print time = V / 8 mm³/s.
Beam (physical/checker.py), every 1 mm from the wall:
  I = Σ [w h³/12 + w h (z_i − z̄)²],  c = max |z − z̄|,  M = F (a − x),  σ = M c / I,  SF = 50 MPa / σ ≥ 2
  δ_tip = ∫ M(x)(L − x) / (E I(x)) dx ≤ L/100 = 2 mm,  E = 3.5 GPa
  sideways tug: strength × 0.5 (across layers);  40 °C: E and yield × 0.6
FEA (physical/fea.py): plane-stress Q4 elements on a 1 mm grid, ν = 0.36, wall face clamped,
  load over 5 mm of the shelf seat; peak von Mises away from clamp/load singularities; same SF and δ limits.</pre></div>
<div class="col"><p class="lead" style="padding:24px 0 48px">Code and data: <a href="{REPO}">{REPO}</a></p></div>
</div></div></body></html>"""
    out = os.path.join(ROOT, "app", "index.html")
    open(out, "w").write(page)
    print("wrote app/index.html:", len(refs), "references,", len(leaderboard()), "model runs")


if __name__ == "__main__":
    main()
