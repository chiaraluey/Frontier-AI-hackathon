# Margin Physical — Design × Revenue

*Margin runs AI designs through physics simulations to see which ones survive.*

**Pitch:** Margin runs AI designs through physics simulations to see which ones survive.

## Abstract

An AI-generated bracket can look convincing and still bend too far when someone leans on the shelf. Margin Physical tests that gap. A model writes a parametric CAD profile for a printable shelf bracket from a nominal design brief. The checker holds the design fixed and applies loads that the brief never disclosed: heavier loads, a shifted contact point, warmer conditions, and a sideways pull. It checks whether the part fits the printer, then computes stress and deflection with a plane-stress finite-element solver or a directional beam calculation. Survival is the fraction of unseen cases the part passes. A rectangular cantilever benchmark compares the solver against beam theory; robust and fragile reference designs show why a nominal pass is not enough. It also estimates bracket material cost; companion tasks probe anchor pullout, tipping, and truss buckling. This is a screening benchmark, not certification or a substitute for testing printed parts.

## 1.0 Introduction

A render can show a beautiful part without telling us whether it holds a load. A print that uses less material can look like a better product until a customer leans on the shelf and the bracket bends. Margin Physical, by the fictional design studio **Tally & Rule**, grades the geometry itself under simulated use. It reports survival alongside material cost. A design that breaks can cost a return and a replacement print; those costs are not estimated here.

Physical code, reference data and figures are on [PR #8](https://github.com/chiaraluey/Frontier-AI-hackathon/pull/8). Physical source links below are pinned to the evaluated revision, `32098e9`.

## 2.0 Methodology

### From model output to off-brief conditions

The model writes a self-contained script defining `PROFILE` (a polygon in the `x,z` plane, in mm) and `WIDTH` (extrusion along `y`). The bracket prints with the profile flat, so layers stack along `y`. The brief specifies a **200 mm** shelf and a **5 kg** front-edge load. The same profile is evaluated on the nominal case and **five** cases omitted from the prompt: **2×** and **4×** downward tip loads, **2×** at mid-shelf, the nominal load at **40 °C**, and a sideways tip tug of **0.5×** nominal force. “Unseen” means absent from the design prompt, not private or guaranteed absent from training ([`bracket_eval.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/bracket_eval.py), `PROMPT`; [`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/checker.py), `BRIEF`, `CASES`).

The bracket is one of **4 tasks**: shelf bracket, wall hook, phone stand and truss bridge. The saved manifest contains **25 cases**, **21 held out**, **15 distinct rule labels** and **8 hand-built references**. The bracket runner generates the model script; the companion tasks expose offline graders for extruded profiles or, for the truss, nodes and member dimensions ([`results/physical/suite.json`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/suite.json); [`physical/suite.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/suite.py); [`bracket_eval.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/bracket_eval.py)).

### What the bracket checker measures

| Measure | Implemented rule |
|---|---|
| Geometry and printability | Check finite coordinates, nonzero shoelace area, no proper self-intersections and positive width. Require sorted bounding-box dimensions no larger than the sorted **220 × 220 × 250 mm** build envelope. The minimum of the extrusion width and material intervals sampled on both profile axes every **0.5 mm** must be at least **1.2 mm**. Check wall and shelf-seat contact, tip reach and continuous sampled sections ([`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/checker.py), `validate`, `min_feature`, `evaluate`). |
| In-plane FEM | Mesh constant-strain triangles on a target **1.5 mm** grid, discarding boundary-cut cells. Clamp wall nodes and apply the vertical load on the shelf seat; read displacement at the shelf tip. Assemble `Kₑ = WIDTH × Aₑ × BᵀDB`, solve `Ku = f`, and compute stress `σ = DBuₑ`. The plane-stress law is `D = E/(1−ν²) × [[1,ν,0],[ν,1,0],[0,0,(1−ν)/2]]`, with `ν = 0.35`. Peak von Mises stress is the maximum of `√(σₓ² − σₓσ_z + σ_z² + 3τₓz²)` outside the applicable clamp and tip-load exclusion zones. Safety factor divides yield stress by that peak. Unit-load results scale linearly with force. The hot case multiplies modulus and yield by **0.6**, increasing deflection by the inverse factor ([`physical/fem.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/fem.py), `mesh`, `solve`; [`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/checker.py), `_case`). |
| Beam cross-check and sideways verdict | For force at `a`, use `M = F × max(a−x,0)`, `σ = Mc/I`, and sum `M(L−x)/(EI) × Δx` for tip deflection. For intervals of depth `hᵢ`, vertical bending uses `I = Σ WIDTH × hᵢ³/12`, `c = max(hᵢ)/2`; sideways bending uses `I = Σ hᵢ × WIDTH³/12`, `c = WIDTH/2`. The sideways safety factor uses **0.5×** yield to represent loading across layers. The beam check decides sideways cases; for vertical cases FEM supersedes it. Baseline PLA modulus and yield are **3.5 GPa** and **50 MPa** ([`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/checker.py), `section_props`, `_case`). |
| Pass and survival | A case passes when geometry and simulation setup succeed, safety factor is at least **2**, and tip deflection is at most `L/100` (**2 mm** here). `Survival = passed unseen cases / all unseen cases`; nominal pass is reported separately, and invalid geometry scores zero ([`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/checker.py), `evaluate`, `_case`). |
| Cost and time | `V = abs(profile area) × WIDTH`; `mass = V × 0.00124 g/mm³`; `material cost = mass × $0.025/g`; `print time = V / (8 mm³/s)`, converted to hours. These estimates do not affect survival ([`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/checker.py), constants and `evaluate`). |

### Companion physics checks

- **Wall hook:** plane-stress FEM supplies the vertical strength and deflection check. The separate top-anchor demand is `F_out + F_down × arm / anchor spacing`; it must not exceed the fixture’s anchor rating divided by the safety factor.
- **Phone stand:** compute the stand’s polygon centroid and the combined stand–phone center of mass. A tap shifts the required floor reaction by `F × height / (mass × g)`. The minimum signed distance to the rectangular footprint’s edges must be strictly positive for both the resting center-of-mass projection and the shifted reaction.
- **Truss bridge:** solve a pin-jointed axial stiffness system with `Kₑ = (EA/Lₑ)bᵀb` and member force `Nₑ = (EA/Lₑ)buₑ`; check `abs(Nₑ)/A` and center-deck displacement. Compressed members must satisfy `P_cr/abs(Nₑ) ≥ 2`, where `P_cr = π²EI/(KLₑ)²`, `K = 1` for pin-ended members and `I = A × min(width, depth)²/12`. An unconstrained mechanism fails.
- **Hook and truss materials:** thermal factors multiply elastic modulus and yield; the cross-layer factor reduces yield only. For the fully reversed cycle, the stress amplitude equals peak stress and must not exceed **0.3×** effective yield. These are screening rules, not a material fatigue model.

The hook additionally requires a **1.2 mm** minimum web over **0.25 mm** cuts and rejects reentrant vertices with a void opening at most **60°**. For the upright stand, down-facing edges away from the bed fail if their angle from vertical, `atan2(abs(Δx), abs(Δz))`, exceeds **45°**. These are geometric print checks, not slicer predictions ([`physical/quality.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/quality.py); [`physical/suite.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/suite.py)).

The companion tasks require all applicable checks for each case; their first case is nominal and excluded from survival ([`physical/suite.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/suite.py), `hook`, `phone_stand`, `truss_bridge`, `material`, `fatigue_pass`, `evaluate`).

## 3.0 What we found

### Simulator validity: cantilever check

The solver was compared with elastic beam theory for a **200 × 45 × 2.5 mm** cantilever under **49.05 N**. Theory uses `δ = FL³/(3EI)` and `σ(x) = 6F(L−x)/(WIDTH × H²)`. The stress comparison is axial stress at **20 mm** from the wall, not the peak von Mises used for grading. Signed errors are `FEM/theory − 1` ([`physical/fem.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/fem.py), `cantilever_validation`; [`results/physical/reference/fem_validation.json`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/reference/fem_validation.json)).

| Target grid (mm) | Elements | Tip deflection FEM / theory (mm) | Signed error | Axial stress FEM / theory (MPa) | Signed error |
|---:|---:|---:|---:|---:|---:|
| 4.0 | 1,100 | 2.0206 / 1.9685 | +2.64% | 10.161 / 10.464 | −2.90% |
| 2.0 | 4,400 | 2.0590 / 1.9685 | +4.59% | 9.471 / 10.464 | −9.49% |
| 1.0 | 18,000 | 2.0764 / 1.9685 | +5.48% | 10.354 / 10.464 | −1.05% |

Refinement moves FEM deflection upward across these grids, not monotonically toward beam theory. Stress error is also nonmonotonic. The largest absolute deviations in this sweep are **5.48%** for deflection and **9.49%** for stress, not general error bounds. The tests cover planted geometry and print defects, load placement, tipping and buckling ([`results/physical/reference/fem_validation.json`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/reference/fem_validation.json); [`tests/test_physical.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/tests/test_physical.py); [`tests/test_physical_suite.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/tests/test_physical_suite.py)).

### Reference separation

| Hand-built design | Nominal | Unseen survival | Mass | Estimated material cost | Source |
|---|---|---:|---:|---:|---|
| Robust tapered gusset | Pass | **5/5 (100%)** | 249.98 g | $6.25 | [robust.json](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/reference/robust.json) |
| Fragile thin plate | Pass | **1/5 (20%)** | 29.14 g | $0.729 | [fragile.json](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/reference/fragile.json) |

The thin plate passed the nominal and mid-shelf checks but failed both heavier tip loads, the hot case and the sideways tug. Both hand-built references for each companion task also passed nominal; their held-out outcomes separated:

| Task | Robust passed | Fragile passed | Source |
|---|---:|---:|---|
| Wall hook | 6/6 | 1/6 | [robust](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/suite/wall_hook/robust.json), [fragile](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/suite/wall_hook/fragile.json) |
| Phone stand | 4/4 | 1/4 | [robust](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/suite/phone_stand/robust.json), [fragile](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/suite/phone_stand/fragile.json) |
| Truss bridge | 6/6 | 2/6 | [robust](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/suite/truss_bridge/robust.json), [fragile](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical/suite/truss_bridge/fragile.json) |

The references are not model results. No physical model pilot is reported in the pinned revision’s [results directory](https://github.com/chiaraluey/Frontier-AI-hackathon/tree/32098e92fda2bdbd2fa329166050f282858fd58e/results/physical); a model runner exists, but no benchmark-wide scores or fine-tuning are claimed.

## 4.0 Limitations

- The suite covers specific part families, not arbitrary CAD. The bracket's sideways load uses a beam approximation. The hook anchor rating, stand’s quasi-static no-sliding assumption, truss’s pin-ended buckling calculation and cyclic stress limit are fixture approximations. The checker does not simulate nonlinear contact, creep, impacts or fatigue life.
- The mesh can lose fine features, and the reference sweep compares one idealized geometry with theory rather than with printed measurements. Large beam deflections are failure flags, not reliable post-failure shapes.
- Dimensional checks are not a slicer. Material estimates exclude energy, labor, supports, rework and returns. These results do not certify a safe bracket.

## 5.0 Implications

### Related work and moat

[Design Arena’s Office/PDF leaderboard](https://www.designarena.ai/leaderboard?tab=office&section=pdf) uses human pairwise votes to rank how outputs look. Margin Physical asks a different question: does the solid survive forces absent from the prompt? Visual polish cannot lower computed stress. Reusable CAD inputs, deterministic load cases, explicit failure predicates and versioned artifacts make the physics verdict repeatable without a new voting panel.

For **Design**, a designer can ask whether a change cuts deformation without adding material everywhere. For **Revenue**, the lowest material bill may not be cheapest once failure means a return. Reporting survival and cost separately keeps a cheap failure from hiding behind a composite score.

## 6.0 Future research

Expand part families and load modes; compare the buckling, tipping and stress predictions with instrumented physical tests. Then test whether simulator feedback improves model revisions on untouched cases and whether checker-guided selection finds cheaper designs at equal survival.

**Sealed batches (planned).** Inspired by [First Proof](https://1stproof.org/), Margin will release dated physics batches while keeping the checker public. Each batch’s geometry and load generators and expected values will remain sealed until models have run, then be published with the results. This limits contamination through public training data before evaluation.

**Independence.** Tally & Rule is fictional and has no model-vendor funding; reported benchmark numbers are traceable to saved artifacts or source code.

**Cite as:** Tally & Rule. *Margin Physical: Do AI-Designed Parts Survive Real-World Loads?* Frontier AI Evals Hackathon, Design × Revenue. [GitHub repository](https://github.com/chiaraluey/Frontier-AI-hackathon).

## Valkyrie packaging — pending

No physical Valkyrie dataset or run is verified in the pinned Physical revision. The table is reserved for Physical, not populated with dashboard results.

| Dataset | Agent | Tasks | Run link | Score |
|---|---|---|---|---|
| TBD — Physical dataset | TBD | TBD | TBD | TBD |

## Reproduce and explore

Run in a checkout of the pinned Physical revision. The offline commands regenerate case measurements, plots, bracket STL, validation and the benchmark page. The optional bracket-only model command requires an OpenAI-compatible endpoint and `OPENAI_API_KEY`. Run untrusted candidate scripts only inside trusted external isolation: the runner’s subprocess is not a security boundary ([Physical README](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/README.md); [`physical/make_reference.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/make_reference.py); [`physical/make_suite.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/physical/make_suite.py); [`bracket_eval.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/bracket_eval.py)).

```sh
git fetch origin devin/1796501341-physical
git switch --detach 32098e92fda2bdbd2fa329166050f282858fd58e
python -m pip install numpy scipy matplotlib pytest
python -m pytest tests/test_physical.py tests/test_physical_suite.py -q
python physical/make_reference.py
python -m physical.make_suite
python physical/make_page.py
# Serve with python -m http.server and open /app/physical.html.
# Optional, inside an isolated environment with credentials configured:
python bracket_eval.py --model '<model-id>' --base-url '<OpenAI-compatible-base-URL>'
```

[Physical implementation and preview PR](https://github.com/chiaraluey/Frontier-AI-hackathon/pull/8) · [Physical demo source](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/32098e92fda2bdbd2fa329166050f282858fd58e/app/physical.html) · [Repository](https://github.com/chiaraluey/Frontier-AI-hackathon) · [Frontier AI Evals](https://portal.frontieraievals.com)

## Demo video — 60-second narration

**Show both bracket renderings and the nominal result.**

> These two shelf brackets both pass the design brief. One uses far less plastic. If all you saw was the render, which would you ship? Margin Physical asks the model for a CAD profile, then tests the solid instead of judging the picture.

**Point out the heavier case and show stress, deflection and case verdicts.**

> Now imagine someone leans on the shelf, the room gets hot, or a bag tugs sideways. We keep the design fixed and change the forces. The simulator checks stress and deflection against explicit limits. The thin plate passes the nominal case, but fails most loads that never appeared in the brief.

**Put survival and cost side by side.**

> The gusset survives every held-out reference case, but it uses more material. That is the trade-off a designer needs to see before printing. Can we keep the same survival and use less plastic? Now we can test that. A part that looks good can still come back as a return.

## Appendix: v0.1 dashboard benchmark

The earlier browser experiment applied the off-brief testing idea to a sales dashboard: hold the design fixed, swap the data and viewport, and check layout and business truth. On its **24** non-sample cells, the robust reference passed **24** and the fragile reference passed **1**; both passed the desktop sample ([fixture definitions](realdata/screens.py), [robust grade](results/design/pipeline_robust/round_0.json), [fragile grade](results/design/pipeline_fragile/round_0.json)). Its [live dashboard demo](https://crash-test-ten.vercel.app) and [validity artifacts](app/validity.json) are historical, not results for Margin Physical.
