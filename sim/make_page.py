"""Build app/sim.html from the reference and model artifacts on disk."""
import base64
from html import escape
import json
from pathlib import Path
import re

from sim.scenarios import BRIEF, CASES


ROOT = Path(__file__).resolve().parent.parent


def card(path, result):
    title = escape(result["model"])
    plot = path.with_name("trajectory.png")
    image = ""
    if plot.is_file():
        encoded = base64.b64encode(plot.read_bytes()).decode("ascii")
        image = f'<img src="data:image/png;base64,{encoded}" alt="{title} trajectory plots; red marks failed frames">'
    rows = []
    for case in result["cases"]:
        counts = " · ".join(f"{rule}: {count}" for rule, count in case["counts"].items() if count)
        label = escape(case["label"]) + (" (seen)" if case["seen"] else "")
        marker = '<span class="ok">Pass</span>' if case["pass"] else '<span class="bad">Fail</span>'
        speed = case.get("speed_check")
        measured = f"{speed['peak_m_s']:g} / {speed['commanded_m_s']:g} m/s" if speed else "—"
        rows.append(f"<tr><td>{label}</td><td>{marker}</td><td>{measured}</td><td>{escape(counts or '—')}</td></tr>")
    errors = escape("; ".join(result.get("errors", [])))
    return f"""<article class="card"><div class="phead"><span class="t">{title}</span></div>
<div class="pb"><p class="lead">Survival <b>{result['survival']:.0%}</b> · sample {'pass' if result['nominal_pass'] else 'fail'}</p>
{f'<p class="bad">{errors}</p>' if errors else ''}{image}
<table><thead><tr><th>Scenario</th><th>Result</th><th>Pre-contact speed / command</th><th>Failed frames by rule</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></article>"""


def main():
    index = (ROOT / "app" / "archive" / "crm.html").read_text()
    style = re.search(r"<style>.*?</style>", index, re.S).group()
    cards = {True: [], False: []}
    for path in sorted((ROOT / "results" / "sim").glob("*/result.json")):
        result = json.loads(path.read_text())
        cards[bool(result.get("reference"))].append(card(path, result))
    refs = "".join(cards[True]) or "<p>No reference runs saved yet.</p>"
    models = "".join(cards[False]) or "<p>No model runs saved yet.</p>"
    cases = "".join(f"<li>{escape(case.label)}</li>" for case in CASES if not case.seen)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Margin Sim: why do AI physics simulations fall apart?</title>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif&family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
{style}
<style>
.nav nav a[href="index.html"],.nav nav a[href="sim.html"]{{display:inline!important}}
.pb{{padding:14px 16px}}.pb img{{width:100%;border:1px solid var(--rule);margin:10px 0}}
table{{width:100%;border-collapse:collapse;text-align:left;font-size:13.5px}}
td,th{{padding:7px;border-bottom:1px solid var(--rule)}}.ok{{color:var(--green)}}.bad{{color:var(--red)}}
.brief{{white-space:pre-line}}.section{{padding-bottom:24px}}
</style></head><body>
<div class="nav"><a class="logo" href="index.html">MARGIN</a><nav><a href="index.html">Physical</a><a class="cur" href="sim.html" aria-current="page">Sim</a></nav></div>
<main class="frame"><div class="crumbs"><span>Margin</span><span>Sim</span><span>2D game physics</span></div><div class="wrap">
<div class="col"><div class="hero"><div class="mono">Margin Sim</div><div class="badge"><i></i>Deterministic physics checker</div>
<h1>Can you jump without going through the wall?</h1>
<p class="lead">A model writes a character physics stepper for a tidy 60 fps game. Margin replays it at other speeds, frame times and geometries. <b>Survival is the share of unseen scenarios that pass every check.</b></p>
<h2 class="q">The brief</h2><p class="lead brief">{escape(BRIEF)}</p>
<h2 class="q">Unseen scenarios</h2><ul class="lead">{cases}</ul>
</div></div>
<div class="col"><h2 class="q">Reference runs</h2><p class="lead section">The naive stepper only checks for overlap after moving. The robust stepper sweeps for contacts in small substeps. Grey shapes are solids; red dots mark failed frames.</p></div>
<div class="panel">{refs}</div>
<div class="col"><h2 class="q">Model runs</h2><p class="lead section">Run <code>python sim_eval.py --model M --base-url https://host/v1</code>, then rebuild this page with <code>python -m sim.make_page</code>.</p></div>
<div class="panel">{models}</div>
<div class="col section"><h2 class="q">What the checker measures</h2>
<p class="lead">Tunneling: the segment between clear frame endpoints intersects a solid and the endpoints straddle opposite faces of its character-expanded bounds. This avoids mistaking a normal departure from a ledge for a pass through it. Penetration: the square overlaps a solid by more than 1 μm. Inside-solid: penetration on the final frame. Rest jitter: more than 2 mm of vertical displacement, more than 0.03 m/s vertical speed, loss of grounded status, or more than 1 cm of horizontal drift during a continuous stretch of no input. Passive energy gain: kinetic plus gravitational potential energy rises more than 0.025 J/kg above its prior low. Missing or non-finite state and missed motion checkpoints also fail the scenario.</p>
<p class="lead">Speed capping: before the first blocking contact on the measured axis, the character must reach at least 90% of the sprint command or scripted initial falling speed. A frame only gets credit for speed supported by both the reported velocity and the distance moved in the commanded direction. Floor support does not block a horizontal sprint.</p>
</div></div></main></body></html>
"""
    (ROOT / "app" / "sim.html").write_text(page)
    print(f"wrote app/sim.html: {len(cards[True])} reference, {len(cards[False])} model")


if __name__ == "__main__":
    main()
