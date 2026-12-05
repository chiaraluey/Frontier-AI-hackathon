# Margin Physical

A deterministic benchmark for physics in AI-designed parts. A model designs for a tidy nominal brief; the checker holds geometry fixed and measures what fails under unseen load, temperature, orientation, or stability conditions.

## Rerun everything (one command)

```sh
./rerun.sh
```

It installs dependencies, runs the tests, regrades the saved model designs, builds the site and serves it at http://localhost:8765.

## Run locally

```sh
python -m pip install numpy scipy matplotlib pytest playwright
python -m pytest tests/test_physical.py tests/test_physical_suite.py -q
python physical/make_reference.py
python -m physical.make_suite
python physical/make_page.py
python app/export_static.py --out site
python -m http.server 8765 -d site
```

Open http://localhost:8765 for the physics suite. The previous dashboard benchmark is archived on the [static-site branch](https://github.com/chiaraluey/Frontier-AI-hackathon/tree/devin/1796498041-static-site).

## Shelf bracket

Same idea, physical design: a model writes a parametric script for a 3D-printed PLA wall shelf bracket from a tidy brief (5 kg at the tip of a 200 mm shelf). A deterministic checker measures the resulting solid and loads it with cases the brief never mentioned.

- **Design format:** pure-Python script defining `PROFILE` (simple polygon of (x, z) mm; wall face x = 0, shelf seat z = 0) and `WIDTH` (extrusion, mm). The part prints lying flat, so layers stack along y. CadQuery was not used (pure-Python geometry keeps the checker dependency-free and exact for extruded profiles).
- **Checks** (`physical/checker.py`):
  1. Valid/watertight: simple polygon, area > 0, WIDTH > 0. Volume V = |area|·WIDTH, mass = V·1.24 g/cm³.
  2. Fits 220×220×250 mm (sorted bbox ≤ sorted build volume); touches the wall face (x = 0) and the shelf seat (top at z = 0), and reaches the 200 mm tip.
  3. Min feature ≥ 1.2 mm: shortest material interval over x- and z-cuts every 0.5 mm, and WIDTH.
  4. Beam check at every 1 mm section from the wall to the tip, using the measured planar section: I = Σ w h_i³/12, c = max h_i/2 (disjoint prongs at a cut share curvature, not a composite section), M = F·(a − x), σ = M·c/I, SF = σ_yield/σ (σ_yield = 50 MPa; ×0.5 layer knockdown when the load pulls across layers, i.e. sideways). Need SF ≥ 2.
  5. Tip deflection by the unit-load method δ = ∫ M(x)(L − x)/(E·I(x)) dx (equals F·L³/(3EI) for a uniform beam), E = 3.5 GPa, need δ ≤ L/100 = 2 mm.
  6. Cost = mass × $0.025/g; print time = V / 8 mm³/s.
- **Simulation (`physical/fem.py`):** 2D plane-stress linear-elastic FEM, constant-strain triangles on a 1.5 mm grid, thickness = WIDTH, ν = 0.35, sparse solve. Cells cut by the profile boundary are discarded, so notches are not bridged; features finer than the grid may be lost. Wall nodes are fixed. The tip load is interpolated onto the shelf seat at x = 200 mm; mid load is spread over 10 mm of the shelf seat around x = 100 mm. Both cases measure δ at the shelf tip using the same interpolation. Peak von Mises gives SF = σ_yield / peak, excluding the first two element columns at the clamp and the two-cell neighborhood of the tip point load (idealized singularities). FEM is the verdict for in-plane cases; the beam formulas above are a cross-check and remain the verdict for the out-of-plane sideways tug. Validation on a 200×45×2.5 mm cantilever with 49 N at the tip (`results/physical/reference/fem_validation.json`) is in the table below.
- **Unseen cases:** 2× and 4× load at the tip, 2× load mid-shelf, nominal at 40 °C (E and σ_yield × 0.6), sideways tug of 0.5× load at the tip. Survival = share passing every check.
- **References:** `physical/designs/robust.py` (tapered gusset, 250 g, survival 100%) and `fragile.py` (2.5 mm flat plate on edge, 29 g: passes nominal, survival 20%). Regenerate with `python physical/make_reference.py && python physical/make_page.py`; page at `app/physical.html`.
- **Runner:** `OPENAI_API_KEY=... python bracket_eval.py --model M --base-url URL` asks an OpenAI-compatible `/chat/completions` endpoint for the script, runs it in a separate `python -I` process with an empty env and a 10 s timeout (not a security boundary), grades it, and writes `results/physical/<model>/{result.json,part.stl,part.png,script.py}`.
- **Tests:** `pytest tests/test_physical.py` (robust vs fragile separation, hand-calc checks, one planted defect per rule, sandbox timeout).

| Grid h (mm) | Elements | δ FEM / theory (mm) | δ err | σ FEM / theory at x=20 (MPa) | σ err |
|---|---|---|---|---|---|
| 4.0 | 1100 | 2.0206 / 1.9685 | +2.6% | 10.161 / 10.464 | -2.9% |
| 2.0 | 4400 | 2.059 / 1.9685 | +4.6% | 9.471 / 10.464 | -9.5% |
| 1.0 | 18000 | 2.0764 / 1.9685 | +5.5% | 10.354 / 10.464 | -1.1% |

Second analytic validation: a 200 × 24 × 10 mm beam with a pin and roller at the ends and a uniform top line load `q = 0.3 N/mm`. The same CST solver predicts midspan deflection and bending stress; beam theory gives `δ = 5qL⁴/(384EI)` and `σ = (qL²/8)c/I`. See [recorded measurements](results/physical/reference/simply_supported_validation.json).

| Grid h (mm) | Elements | δ FEM / theory (mm) | δ err | σ FEM / theory at midspan (MPa) | σ err |
|---|---|---|---|---|---|
| 4.0 | 600 | 0.1510 / 0.1550 | −2.6% | 1.454 / 1.562 | −6.9% |
| 2.0 | 2400 | 0.1585 / 0.1550 | +2.2% | 1.534 / 1.562 | −1.8% |
| 1.0 | 9600 | 0.1607 / 0.1550 | +3.7% | 1.558 / 1.562 | −0.3% |

### Physics simulation suite

Run `python -m physical.make_suite && python physical/make_page.py` to regenerate the manifest, paired reference measurements, plots and benchmark page. Solve an input locally via `physical.suite.evaluate(task, design)`. The OpenAI runner's original shelf-bracket CLI is unchanged. The reference results are not model scores.

| Task | Nominal fixture | Unseen conditions and verdict |
|---|---|---|
| Shelf bracket | 5 kg, 200 mm shelf | Existing cantilever cases above. |
| Wall hook | 25 N downward at the saddle (60 mm), retaining lip beyond it | Heavy bag, outward peel, 40/60 °C, alternating load, and unfavorable print direction. Plane-stress FEM measures vertical stress and deflection (limit 1.5 mm); separate top-anchor reaction is `Fout + Fdown·60/d`, with anchor spacing `d = wall pad height − 10 mm`; SF ≥ 2 against a fixture-rated 400 N anchor. Direct outward force goes entirely to the top anchor as a conservative approximation. |
| Phone stand | 200 g, 150 mm phone at 65°, seat at (15, 8) mm | Taps of both signs and a laterally displaced phone. The floor-contact vertices span an extruded support rectangle. The stand centroid uses the polygon shoelace centroid; combine it with the phone midpoint by mass. A horizontal force at height `h` shifts the floor reaction from the combined COM by `Fh/(mg)`. Both COM projection and tapped reaction must remain inside the support polygon. This is quasi-static tipping, not impact or friction/sliding simulation. |
| Truss bridge | 200 mm deck with a pin at x=0 and roller at x=200; 30 N at the center deck node | Cargo, 40/60 °C, alternating load, and unfavorable print direction. Axial truss FEM has `K_e = (EA/L) bᵀb`, `N_e = (EA/L) b u_e`, `σ = |N_e|/A` and a 0.8 mm deck deflection limit. Compression members require `P_cr/|N_e| ≥ 2`, where `P_cr = π²EI/(KL)²`, `K = 1` (pin-ended) and `I = A·min(width, depth)²/12` (weak axis). Bridges with rigid-body mechanisms are rejected. |

For the hook and truss, `E(T) = kE₀` and `σ_yield(T) = kσ_yield,0`, with illustrative factors `k = 1.00, 0.60, 0.25` at 20, 40, and 60 °C. The unfavorable layer direction halves effective yield, not stiffness. For fully reversed cyclic loads, require stress amplitude `σ_a = (σ_max − σ_min)/2 ≤ 0.3σ_yield(T)` with the orientation correction applied to yield if relevant. Truss compression is checked in both directions in this case: upward loading reverses every axial-force sign. These are deterministic screening assumptions, not measured properties of a specific PLA filament, joint, or finished print.

Contact is checked on the submitted geometry, not inferred from the mesh. The hook needs an upward horizontal surface at the saddle; the FEM grid is split at that surface and at the load location. Its lip must rise at least 2 mm above the saddle beyond the load. The phone is an 8 mm thick leaned rectangle: its nominal seat corner must touch the profile without interior overlap. The truss must have connected horizontal deck members at z = 0 from the pin through the load node to the roller.

Print checks: hook web thickness takes the shortest material interval over orthogonal cuts every 0.25 mm and the extrusion width (need ≥1.2 mm). A reentrant hook vertex is flagged when its void opening is ≤60°, equivalent to a signed turn ≤−120° (`atan2(cross, dot)` on a counterclockwise outline). The stand prints upright: a down-facing segment away from the bed is flagged when its angle from vertical `atan2(|Δx|, |Δz|)` exceeds 45°. These are profile checks; they do not approximate fillet stress concentrations or slicer-specific bridges and supports.
