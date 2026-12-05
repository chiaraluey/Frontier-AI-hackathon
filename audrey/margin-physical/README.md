# Margin Physical

**Design track × CAD.** An AI-written CAD part can pass the load written in the brief and still fail the first time someone leans on the shelf. Margin Physical keeps the design fixed and changes the load. It loads a model's 3D-printed shelf bracket with cases the brief never mentioned, and checks the grader's own physics with an independent finite-element solver. This is the physical-design version of the [Margin real-data design eval](https://github.com/chiaraluey/Frontier-AI-hackathon).

## Setup

The model gets a short brief and writes a standard-library Python script that defines the bracket as an extruded side profile: `PROFILE`, a simple polygon of (x, z) points in mm with the wall face at x = 0 and the shelf seat at z = 0, and `WIDTH`, the extrusion in mm. The part prints lying flat, so layers stack across the width.

> Design a 3D-printed PLA wall shelf bracket. The shelf is 200 mm deep and holds 5 kg at its front edge. Top edge of the bracket is the shelf seat (z = 0), the wall face is x = 0. Must fit a 220x220x250 mm printer.

[`run_physical.py`](run_physical.py) sends the brief to Vercel AI Gateway (`AI_GATEWAY_API_KEY`) or OpenAI (`OPENAI_API_KEY`) and runs the returned script in a separate `python -I` process with an empty environment, a temporary working directory and a 10 s timeout. That is isolation, not a security boundary.

**Revise and retest.** After grading, the model revises its own part for up to 2 more rounds (`--rounds`), stopping early when nothing is left to fix. **Tickets** gets client complaints generated from the FEA verdicts for the brief and the **feedback** cases (lean2x, hot40). **Blind** gets only "make it sturdier for everyday real-world use". The **held-out** cases (lean4x, mid2x, tug) never appear in any message, so held-out survival tests whether a fix transfers. Each run saves every round's `script.py`, `part.stl`, `part.png` and `result.json`, plus `summary.json`, in `results/physical/<model>__<condition>__run<k>/`.

## The real-world loads

| Case | Load | Why it happens |
|---|---|---|
| nominal (seen in the brief) | 5 kg at the tip | the brief |
| lean2x | 10 kg at the tip | someone leans on the shelf |
| lean4x | 20 kg at the tip | someone leans hard |
| mid2x | 10 kg at mid-shelf | heavy books in the middle |
| hot40 | 5 kg at 40 °C; E and yield × 0.6 | sunny window, attic, car |
| tug | 2.5 kg sideways at the tip | a shelf pulled sideways; loads across print layers (strength × 0.5) |

**Real-world survival** (the headline) is the share of the five unseen cases that pass every check under the FEA re-check. Beam-theory survival is reported alongside it.

## Checker: geometry

[`physical/checker.py`](physical/checker.py):

- **Valid and watertight:** at least 3 finite vertices, nonzero area, no self-intersecting edges, positive width. An extruded simple polygon is a closed manifold.
- **Fits the printer:** sorted bounding box ≤ sorted (220, 220, 250) mm.
- **Thinnest wall:** the shortest material interval over x- and z-cuts every 0.5 mm, and `WIDTH`, must be at least 1.2 mm.
- **Reaches the tip:** the arm spans from the wall to 200 mm with no gap.
- **Cost:** mass = volume × 1.24 g/cm³; cost = mass × $0.025/g; print time = volume / 8 mm³/s.

## Checker: physics

**Beam theory** ([`physical/checker.py`](physical/checker.py)). At every 1 mm section from the wall, section properties come from the actual planar cut: I = Σ[w h³/12 + w h (z_i − z̄)²], c = max|z − z̄|. Then M = F·(a − x), σ = M·c/I, and the safety factor SF = σ_yield/σ must be ≥ 2 (σ_yield = 50 MPa). Tip deflection uses the unit-load method, δ = ∫ M(x)(L − x)/(E·I(x)) dx with E = 3.5 GPa, and must be ≤ L/100 = 2 mm.

**2D FEA re-check** ([`physical/fea.py`](physical/fea.py)). Beam theory assumes every piece of a cut works as one section. The FEA solver does not:

- plane-stress bilinear (Q4) elements on a 1 mm grid, thickness = `WIDTH`, ν = 0.36, same E and yield;
- wall face clamped (the same idealisation as the beam checker); load spread over the last 5 mm of the shelf seat, or over 5 mm around mid-shelf;
- peak von Mises stress excludes elements within 4 mm of the clamp and 9 mm of the load, where point-support and point-load singularities make element stresses depend on the mesh;
- the sideways tug is out-of-plane and keeps the beam verdict.

Every `result.json` stores both verdicts: `survival` (beam) and `physics.survival` (FEA).

## Is the checker right?

[`tests/test_physical.py`](tests/test_physical.py) plants one defect per rule (self-intersection, too big for the printer, thin wall, weak section, too flexible, short arm, heat derating) and checks hand calculations. The FEA matches the Timoshenko cantilever closed form within 5% and the beam checker within 0.4% on a uniform plate. Halving the mesh to 0.5 mm changes tip deflection by less than 0.5%.

Two hand-made reference designs, no model involved:

| Design | Mass | Passes the brief | Beam survival | FEA survival |
|---|---:|---|---:|---:|
| [`robust.py`](physical/designs/robust.py): tapered gusset | 250 g | yes | 100% | 100% |
| [`fragile.py`](physical/designs/fragile.py): 2.5 mm plate on edge | 28 g | yes | 20% | 20% |

**Beam vs FEA on 68 designs** ([`physical/crosscheck.py`](physical/crosscheck.py), [full results](results/physical/crosscheck/SUMMARY.md)): the two agree on **299 of 340** in-plane verdicts. All 41 disagreements are beam-pass, FEA-fail.

| Family | Designs | FEA ÷ beam tip deflection (median) | Pass the brief: beam / FEA | Survive all: beam / FEA |
|---|---:|---:|---:|---:|
| flat plate | 24 | 1.02× | 19 / 19 | 0 / 0 |
| tapered gusset | 18 | 1.11× | 18 / 18 | 6 / 6 |
| arm + diagonal strut | 6 | 1.14× | 6 / 6 | 0 / 0 |
| L-bracket, sharp inside corner | 9 | 1.08× | 1 / 0 | 0 / 0 |
| two arms joined only at the tip | 9 | 56× | 9 / 0 | 0 / 0 |

Two thin arms joined only at the tip pass under beam theory, which treats them as one deep I-section; FEA shows they bend separately (`slotted_t6_w6`: 0.71 mm vs 39.9 mm tip deflection). The lightest design that meets the brief weighs 10.5 g; the lightest that survives every unseen case weighs 125 g.

![FEA von Mises stress: robust reference, slotted bracket, L-bracket](results/physical/crosscheck/fea_stress.png)

Model results: not run yet.

## Run it

Python 3.10+.

```sh
python -m pip install -r requirements.txt
python -m pytest tests -q
python physical/make_reference.py      # robust / fragile references
python -m physical.crosscheck          # 68-design beam vs FEA sweep (about 40 s)
python app/server.py                   # results page at http://localhost:8765
AI_GATEWAY_API_KEY=... python run_physical.py --model MODEL_ID --runs 3
python regrade.py                      # re-grade every saved model run with the current checker
```

| Path | What it is |
|---|---|
| `physical/checker.py` | brief, load cases, geometry and beam checks |
| `physical/fea.py` | 2D plane-stress FEA re-check |
| `physical/crosscheck.py` | parametric sweep, beam vs FEA |
| `physical/designs/` | hand-made robust and fragile references |
| `physical/render.py` | STL export and render |
| `run_physical.py` | asks a model for a design, runs it sandboxed, grades it |
| `regrade.py` | re-grades saved model runs |
| `app/` | static results page (`make_page.py`), leaderboard, local server |
| `results/physical/` | reference grades, sweep results, model runs |

## Related work and what is different

- Design Arena and 3D preference boards rank renders by human votes; nothing is loaded.
- Text-to-CAD benchmarks (CAD-Recode, Text2CAD, CADPrompt) score geometric similarity to a reference shape. Here there is no reference shape: any geometry that survives the loads passes.
- Topology optimisation and FEA packages are engineering tools for people, not model benchmarks.

## Limits

- One part, extruded profiles only: no holes, ribs, fillets or screw positions. The whole wall face is clamped in both solvers.
- Linear-elastic, static, isotropic PLA with one layer knockdown and one heat factor. No creep, fatigue, buckling of thin webs or print defects.
- The 2D FEA covers the in-plane cases only; the sideways tug still uses beam theory.
- Sharp inside corners give mesh-dependent peak stress; the 1 mm mesh is a fixed standard, not a converged value.
- The 68-design sweep is hand-built. It shows where the checker is wrong, not how often model-written parts hit those cases.
- Neither solver has been checked against a printed and loaded bracket.
