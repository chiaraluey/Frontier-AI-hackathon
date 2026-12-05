# Margin: Where AI designs break

*We put AI-designed parts through physics simulation and map exactly where they fail.*

**Pitch:** We put AI-designed parts through physics simulation and map exactly where they fail.

Frontier AI Evals Hackathon · Design track

## Abstract

We put AI-designed parts through physics simulation and map exactly where they fail. A model draws the side profile of a shelf bracket and sets its width. The checker keeps that shape fixed and changes what happens to it: someone leans on the shelf, an object sits closer to the wall, the room heats up, or something pulls sideways. For downward forces, a finite-element solver clamps the wall edge and measures stress in the bracket and movement at the tip. A beam calculation handles the sideways pull. The thin reference plate passes the original brief. It bends too far under a heavier tip load and misses both the strength and deflection limits under a sideways tug. Other tasks check hook anchors, phone stand tipping, and truss buckling. We compare the solver against beam theory on three meshes. The benchmark tests how well a design handles loads outside the original brief.

## 1.0 Introduction

A shelf bracket can look fine and bend too far when someone leans on it. For the Design track, Margin Physical tests the CAD geometry an AI model produces. It shows what goes wrong under load: a bracket tip moves too far, a hook puts too much force on its anchor, or a stand tips.

Physical code, reference data and figures are on [PR #8](https://github.com/chiaraluey/Frontier-AI-hackathon/pull/8). Physical source links below are pinned to the evaluated revision, `7a7a549`.

## 2.0 Methodology

### What we load and why

The model writes a Python script with `PROFILE`, a polygon in the `x,z` plane in millimetres, and `WIDTH`, the extrusion along `y`. The bracket prints with the profile flat on the bed, so layers stack along `y`. The brief gives a 200 mm shelf and a 5 kg load at its front edge. The checker keeps the geometry fixed for every case ([`bracket_eval.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/bracket_eval.py), `PROMPT`; [`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/checker.py), `BRIEF`, `CASES`).

| Held-out bracket case | What changes physically |
|---|---|
| `lean2x`, `lean4x`: 2× and 4× downward force at the tip | A lean adds force where the lever arm is longest. The bending moment at the wall grows in proportion to the force. |
| `mid2x`: 2× force halfway in | A heavy object closer to the wall has a shorter lever arm. The wall moment matches nominal, but the outer half carries no bending moment in the beam calculation. |
| `hot40`: original force at 40 °C | The PLA model reduces stiffness and yield strength. The same force now produces more deflection. |
| `tug`: 0.5× nominal force sideways at the tip | A sideways pull bends the bracket about the other section axis and uses a reduced strength across the layer stack. |

“Held out” means omitted from the design brief. The cases are public. The full suite has 4 tasks, 25 cases (21 held out), 15 distinct rule labels and 8 hand-built references. The bracket has a model runner. The wall hook and phone stand take extruded profiles; the truss grader takes nodes and member sizes ([suite manifest](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/suite.json); [`physical/suite.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/suite.py)).

### What the bracket checker measures

**Geometry.** The checker requires finite coordinates, nonzero shoelace area, no proper self-intersections and positive width. The sorted bounding-box dimensions must fit the sorted 220 × 220 × 250 mm build envelope. The extrusion and material intervals sampled along both profile axes every 0.5 mm must be at least 1.2 mm thick. The checker also looks for wall and shelf-seat contact, tip reach and gaps in the sampled arm sections ([`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/checker.py), `validate`, `min_feature`, `evaluate`).

**Mesh and supports.** The plane-stress solver uses a grid with a target spacing of 1.5 mm for the bracket. It drops cells cut by the profile boundary and splits each retained cell into two triangles, alternating the diagonal. Each triangle has linear displacement and constant strain. The extrusion width is its out-of-plane thickness. Both in-plane displacements are fixed at the wall. At the tip, the downward force goes on a single seat node if one lies at the load point, or is split between the two nodes on the seat edge that straddle it. The mid-shelf force is spread evenly across seat nodes within ±5 mm of the load point. The solver reads downward displacement at the shelf tip using the same interpolation as for tip loading ([`physical/fem.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/fem.py), `mesh`, `_tip_contact`, `solve`; [`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/checker.py), `FEM_H`).

**Material and stress.** The model is linear elastic, with PLA modulus `E = 3.5 GPa`, Poisson ratio `ν = 0.35` and baseline yield `σᵧ = 50 MPa`. The plane-stress matrix is `D = E/(1−ν²) × [[1,ν,0],[ν,1,0],[0,0,(1−ν)/2]]`. With triangle area `Aₑ` and strain-displacement matrix `B`, the solver assembles `Kₑ = WIDTH × Aₑ × BᵀDB`, solves `Ku = f` on free degrees of freedom and computes `σ = DBuₑ`. It grades the peak of `√(σₓ² − σₓσ_z + σ_z² + 3τₓz²)`. It excludes elements with centroids less than two horizontal grid steps from the wall. For tip loading it also excludes centroids inside an ellipse centered on the load, with radii of two grid steps along each axis. This keeps the idealized clamp and point load from deciding the peak. The bracket checker scales unit-load solutions by force. At 40 °C it multiplies both modulus and yield by 0.6. For the same force that leaves stress unchanged in this model, divides deflection by 0.6 and lowers the safety factor ([`physical/fem.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/fem.py), `solve`; [`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/checker.py), `_case`).

**Beam check.** At a section `x` under force `F` applied at `a`, bending moment is `M = F × max(a−x,0)`. The beam check computes stress as `Mc/I` and sums `M(L−x)/(EI) × Δx` for tip displacement. For material intervals of depth `hᵢ`, vertical bending uses `I = Σ WIDTH × hᵢ³/12` and `c = max(hᵢ)/2`. Sideways bending uses `I = Σ hᵢ × WIDTH³/12` and `c = WIDTH/2`. The sideways case uses half the baseline yield to account for loading across layers. The beam result grades the sideways tug; the finite-element result grades downward loads ([`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/checker.py), `section_props`, `_case`).

**Pass rule.** Once geometry and simulation setup pass, the ratio of effective yield to stress must be at least 2 and tip displacement must be at most `L/100` (2 mm for this shelf). Survival is the share of held-out cases passed. The nominal verdict is separate. The bracket report's `critical_x_mm` and `failing_x_mm` always come from the beam calculation, even when FEM decides the case. They do not locate the peak FEM element ([`physical/checker.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/checker.py), `evaluate`, `_case`).

The [checker](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/checker.py) also estimates material cost at $0.025/g, separately from the design grade.

### Companion physics checks

**Wall hook.** The same plane-stress solver applies the downward force on the hook seat at a 60 mm arm, on a 2 mm target grid. It checks peak stress and seat deflection against effective yield divided by 2 and a 1.5 mm deflection limit. The fixture puts the two anchors 5 mm in from the pad ends. Its separate pullout check assigns the direct outward force and the overturning moment to the top anchor: `F_out + F_down × arm / anchor spacing`. The fixture rating is 400 N, so the allowed demand is 200 N. The outward peel force goes into the anchor calculation.

**Phone stand.** The stand's polygon centroid and the phone position give a combined, mass-weighted center of mass. The floor footprint runs between the lowest profile points in `x` and spans the extrusion width in `y`. Without sliding, a tap shifts the required floor reaction in each direction by `F × height / (mass × g)`. Both the resting projection and the shifted reaction must sit strictly inside the footprint. The margin is the smallest signed distance to its four edges.

**Truss bridge.** The left support fixes both translations; the right fixes vertical translation. The force points down at the center deck node. Each pin-jointed member has stiffness `Kₑ = (EA/Lₑ)bᵀb` and axial force `Nₑ = (EA/Lₑ)buₑ`, where `b` projects relative end displacement onto the member axis. The checker uses `abs(Nₑ)/A` for strength and a limit of `200/250 = 0.8 mm` at the center deck. In compression, it also requires `P_cr/abs(Nₑ) ≥ 2`. The Euler load is `P_cr = π²EI/(KLₑ)²`, with `K = 1` for pin-ended members and `I = A × min(width, depth)²/12` for the weak axis. An unrestrained mechanism fails before these checks.

**Heat and cycling.** For the hook and truss, the temperature factors on modulus and yield are 0.6 at 40 °C and 0.25 at 60 °C. The cross-layer factor halves yield only. The cycle is treated as fully reversed, so its stress amplitude is the peak stress. The fatigue check limits it to 0.3 times effective yield.

**Print geometry.** The hook requires a 1.2 mm minimum web over cuts spaced 0.25 mm apart and rejects inside corners with a void opening of 60° or less. A down-facing stand edge away from the bed fails if its angle from vertical, `atan2(abs(Δx), abs(Δz))`, exceeds 45°. Each companion case must pass every applicable check. Its first case is nominal and does not count toward survival ([`physical/quality.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/quality.py); [`physical/suite.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/suite.py), `hook`, `phone_stand`, `truss_bridge`, `material`, `fatigue_pass`, `evaluate`).

## 3.0 What we found

### Simulator validity: cantilever check

We compared the solver with elastic beam theory for a 200 × 45 × 2.5 mm rectangular cantilever under 49.05 N at the tip. Theory gives `δ = FL³/(3EI)` and `σ(x) = 6F(L−x)/(WIDTH × H²)`. For the stress comparison the code takes the largest absolute axial stress among elements with centroids within half a horizontal grid step of the 20 mm probe. Case grading uses a different quantity: peak von Mises stress. The signed error is `FEM/theory − 1` ([`physical/fem.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/fem.py), `cantilever_validation`; [`results/physical/reference/fem_validation.json`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/reference/fem_validation.json)).

| Target grid (mm) | Elements | Tip deflection FEM / theory (mm) | Signed error | Axial stress FEM / theory (MPa) | Signed error |
|---:|---:|---:|---:|---:|---:|
| 4.0 | 1,100 | 2.0206 / 1.9685 | +2.64% | 10.161 / 10.464 | −2.90% |
| 2.0 | 4,400 | 2.0590 / 1.9685 | +4.59% | 9.471 / 10.464 | −9.49% |
| 1.0 | 18,000 | 2.0764 / 1.9685 | +5.48% | 10.354 / 10.464 | −1.05% |

The finer grids give more tip deflection, moving farther from the beam answer. The stress difference grows on the middle grid, then shrinks on the finest grid. The largest differences in this sweep are 5.48% for deflection and 9.49% for stress. This one rectangular test does not establish mesh convergence or bound errors on other shapes. The software tests also cover planted geometry and print defects, load placement, tipping and buckling ([`results/physical/reference/fem_validation.json`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/reference/fem_validation.json); [`tests/test_physical.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/tests/test_physical.py); [`tests/test_physical_suite.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/tests/test_physical_suite.py)).

The same triangle solver also handles a simply supported 200 × 24 × 10 mm beam. One end is pinned, the other can roll, and the top carries a uniform line load of 0.3 N/mm. The comparison is at midspan: `δ = 5qL⁴/(384EI)` and `σ = (qL²/8)(H/2)/I`. Across the 4, 2 and 1 mm target grids, signed deflection errors are −2.60%, +2.24% and +3.69%; signed axial stress errors are −6.92%, −1.80% and −0.30%. Refinement brings stress closer to beam theory in this test; the deflection error changes sign and then grows ([solver](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/fem.py), `simply_supported_validation`; [saved measurements](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/reference/simply_supported_validation.json)).

### Where the reference parts fail

Both hand-built brackets pass nominal. The [thin plate](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/reference/fragile.json) also passes the mid-shelf case. Move that same doubled force to the tip and the plate moves 3.650 mm, past the 2 mm limit. At a higher tip load, it misses the strength rule too.

| Failed case | Failed rule and recorded location |
|---|---|
| `lean2x`: double force at the tip | FEM deflection fails at the tip (3.650 mm). Strength passes. |
| `lean4x`: quadruple force at the tip | FEM deflection fails at the tip (7.301 mm). The FEM safety factor also falls to 1.18. The JSON does not locate the peak FEM element. The separate beam calculation flags sampled sections from 0.5 to 82.5 mm from the wall. |
| `hot40`: original load at 40 °C | FEM deflection fails at the tip (3.042 mm). Strength passes. |
| `tug`: sideways pull at the tip | The beam check fails both rules. Its lowest safety factor is 0.25 at the section 0.5 mm from the wall. It flags sections through 174.5 mm. Its 305.331 mm tip result is far beyond the 2 mm limit. Read it as a failure flag, not a literal displacement. |

The [tapered gusset](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/reference/robust.json) fails none of these checks. Its held-out result is 5/5 (100%), compared with 1/5 (20%) for the thin plate.

Both references for each companion task pass nominal, and the stronger references have no held-out failures.

| Task | Failed cases and rules in the weaker reference | Held out: stronger / weaker |
|---|---|---|
| Wall hook | `heavy_bag`, `warm40`, `hot60`, `repeated` and `cross_layer` all exceed the top anchor's pullout limit. Strength and deflection pass. The outward `peel` case passes. | 6/6 / 1/6 ([stronger](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/suite/wall_hook/robust.json), [weaker](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/suite/wall_hook/fragile.json)) |
| Phone stand | `light_tap` and `hard_tap` move the required floor reaction past the positive-`x` edge. `off_center` moves it past the positive-`y` edge. All three fail the tap tipping rule while resting stability passes. | 4/4 / 1/4 ([stronger](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/suite/phone_stand/robust.json), [weaker](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/suite/phone_stand/fragile.json)) |
| Truss bridge | `heavy_cargo`, `warm40`, `hot60` and `repeated` fail the Euler buckling rule. The report gives the minimum safety factor without naming the compression member. `hot60` also exceeds the center-deck deflection limit. | 6/6 / 2/6 ([stronger](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/suite/truss_bridge/robust.json), [weaker](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical/suite/truss_bridge/fragile.json)) |

These are hand-built references. The pinned [results directory](https://github.com/chiaraluey/Frontier-AI-hackathon/tree/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/results/physical) contains no physical model pilot.

### Pilot: open-weight models on the shelf bracket

This is a small pilot with open-weight models only. Each model wrote bracket profiles that we ran through the same checker. No proprietary models were run.

| Model | Samples saved | Survival per sample | Mean survival | Outcome |
|---|---|---|---|---|
| gpt-oss-20b | 3 | 0.8, 0, 0 | 26.7% | All three reached the load cases. Sample 1 passed nominal and failed only `lean4x`. Samples 2 and 3 failed nominal and every unseen case. |
| Qwen3-Coder-30B-A3B-Instruct | 3 | 0, 0, 0 | 0% | All three were rejected by geometry checks before any load ran. Every profile failed to reach the 200 mm shelf tip and had missing bracket sections; samples 2 and 3 also had no wall or shelf-seat contact. |
| gpt-oss-120b | 2 | 0, 0 | 0% | Both were rejected before loads ran: neither reached the shelf tip, and both had sections missing from x = 20.5 mm (180 missing sections). |

Among designs that reached the simulator, `lean4x` (4× tip load) failed most often: in 3 of 3 gpt-oss-20b samples. Each other unseen case failed in 2 of 3. Sources: [gpt-oss-20b](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/8962101/results/physical/openai_gpt-oss-20b/summary.json), [Qwen3-Coder](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/8962101/results/physical/Qwen_Qwen3-Coder-30B-A3B-Instruct/summary.json), [gpt-oss-120b](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/8962101/results/physical/openai_gpt-oss-120b/summary.json) (commit `8962101`, physical branch).

### Where the beam grader misses failures

[Audrey Wan's Margin Physical study](https://github.com/audreyywan/margin-physical) ran a separate beam checker and a 2D plane-stress solver with bilinear quadrilateral (Q4) elements. Across 68 bracket designs, they agree on 299 of 340 in-plane verdicts. In all 41 disagreements, the beam grader passes the design and FEA fails it. The sideways tug keeps its beam verdict and is outside that comparison ([cross-check results](https://github.com/audreyywan/margin-physical/blob/51adb1d29ce86fdb956573200036b0fafe3521bf/results/physical/crosscheck/SUMMARY.md)).

One bracket has two arms joined only at the tip. The beam model treats them as one deep section and gives 0.71 mm of tip deflection under the nominal load. In the Q4 model they bend separately and the tip deflects 39.9 mm. The design fails the strength check as well. The lightest design that passes the nominal brief under that beam grader weighs 10.5 g; the lightest FEA nominal pass is 19.5 g. The lightest that passes every unseen case under either grader weighs 125 g. A beam-only pass can hide a failure on the original brief, even before the load changes ([cross-check results](https://github.com/audreyywan/margin-physical/blob/51adb1d29ce86fdb956573200036b0fafe3521bf/results/physical/crosscheck/SUMMARY.md)).

In Wan's uniform cantilever check, Q4 tip deflection is within 5% of the Timoshenko closed form. Her repo reports less than a 0.5% change in tip deflection when the grid is halved from 1 mm to 0.5 mm. That validation is for her Q4 solver on that part, separate from our triangle mesh sweep ([validation notes](https://github.com/audreyywan/margin-physical/blob/51adb1d29ce86fdb956573200036b0fafe3521bf/README.md#is-the-checker-right), [cantilever test](https://github.com/audreyywan/margin-physical/blob/51adb1d29ce86fdb956573200036b0fafe3521bf/tests/test_physical.py)).

## 4.0 Limitations

The suite covers specific part families. The sideways bracket model is a beam approximation. The hook uses an assumed anchor rating, the stand assumes no sliding, and the truss assumes pin-ended members. The checker does not model nonlinear contact, creep, impact or fatigue life.

A grid can miss fine features. The validation compares idealized calculations, with no measurements from loaded prints. Dimensional checks cannot tell you what a slicer will do. Use these results to screen parts before physical tests; they do not certify a safe bracket.

## 5.0 Implications

[Design Arena's Office/PDF leaderboard](https://www.designarena.ai/leaderboard?tab=office&section=pdf) uses human votes on how outputs look. Here the evidence is a load, a measured quantity and a rule the design missed. A designer can change the geometry and rerun the same load to see whether the part bends less or holds a wider safety margin.

## 6.0 Future research

Load printed parts and measure where they bend, tip or buckle. Compare those readings with the simulator. Then test whether telling a model which rule failed helps it fix a part that still has to face new load cases.

**Sealed batches (planned).** Following [First Proof](https://1stproof.org/), we plan to date each new batch of tests and keep the checker public. We'll hold back the batch's geometry and load generators and expected results until the model runs finish. Then we'll publish them so others can rerun the tests.

**Independence.** Tally & Rule is fictional and has no model-vendor funding; reported benchmark numbers are traceable to saved artifacts or source code.

**Cite as:** Tally & Rule. *Margin: Where AI designs break*. Frontier AI Evals Hackathon, Design track. [GitHub repository](https://github.com/chiaraluey/Frontier-AI-hackathon).

## Valkyrie packaging — pending

No physical Valkyrie dataset or run is verified in the pinned Physical revision. The table is reserved for Physical, not populated with dashboard results.

| Dataset | Agent | Tasks | Run link | Score |
|---|---|---|---|---|
| TBD — Physical dataset | TBD | TBD | TBD | TBD |

## Reproduce and explore

Run in a checkout of the pinned Physical revision. The offline commands regenerate case measurements, plots, bracket STL, validation and the benchmark page. The optional bracket-only model command requires an OpenAI-compatible endpoint and `OPENAI_API_KEY`. Run untrusted candidate scripts only inside trusted external isolation: the runner’s subprocess is not a security boundary ([Physical README](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/README.md); [`physical/make_reference.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/make_reference.py); [`physical/make_suite.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/physical/make_suite.py); [`bracket_eval.py`](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/bracket_eval.py)).

```sh
git fetch origin devin/1796501341-physical
git switch --detach 7a7a549e3cb086105c97865f7c39bf73b9cfa5b8
python -m pip install numpy scipy matplotlib pytest
python -m pytest tests/test_physical.py tests/test_physical_suite.py -q
python physical/make_reference.py
python -m physical.make_suite
python physical/make_page.py
# Serve with python -m http.server and open /app/physical.html.
# Optional, inside an isolated environment with credentials configured:
python bracket_eval.py --model '<model-id>' --base-url '<OpenAI-compatible-base-URL>'
```

[Live site](https://crash-test-ten.vercel.app) · [Playable in-browser FEM simulator](https://crash-test-ten.vercel.app/simulator.html) · [Physical implementation and preview PR](https://github.com/chiaraluey/Frontier-AI-hackathon/pull/8) · [Physical demo source](https://github.com/chiaraluey/Frontier-AI-hackathon/blob/7a7a549e3cb086105c97865f7c39bf73b9cfa5b8/app/physical.html) · [Repository](https://github.com/chiaraluey/Frontier-AI-hackathon) · [Frontier AI Evals](https://portal.frontieraievals.com)

## Demo video: 60-second narration

**Show both bracket renderings and the nominal result.**

> We put AI-designed parts through physics simulation and map exactly where they fail. Here are two shelf brackets. Both pass the load in the brief. Now watch what happens when the same thin plate takes twice the force at the front edge.

**Show the tip displacement and the sideways beam result.**

> The tip drops three point six five millimetres. The limit is two. Under a heavier lean the plate also misses the strength cutoff. A sideways pull fails both checks. The lowest safety factor is near the wall.

**Show the gusset under the same loads, then the phone stand's support plot.**

> The tapered gusset passes those same loads. That tells us what to fix before printing: the thin plate needs less movement at the tip and more strength in sideways bending. We use the same idea for other parts. On the phone stand, a sideways tap moves the required floor reaction past the side of the base. In the model, that's where it tips.

## Appendix: v0.1 dashboard benchmark

The earlier [dashboard benchmark](https://crash-test-ten.vercel.app) swapped data and viewport sizes to check layout and totals. Both references passed the desktop sample. On [24 non-sample cells](realdata/screens.py), one passed [24](results/design/pipeline_robust/round_0.json) and the other passed [1](results/design/pipeline_fragile/round_0.json). These are separate from the physics results.
