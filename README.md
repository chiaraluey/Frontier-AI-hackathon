# Margin

**Design track × Revenue.** AI-designed sales dashboards can look finished on tidy data and fail when a customer opens their CRM export on a phone. Like a load test for a structure, Margin holds the design fixed and varies the load: text length, number width, row count and available space. The name joins design margin and revenue margin: a polished pipeline total is useless if it omits deals or hides amounts.

## Setup

The model plays a designer at **Tally & Rule**, a fictional studio. The only screen is a sales pipeline overview. The brief supplies eight tidy, presorted deals and requests self-contained HTML that renders `window.__DATA__`, with marked rows, metrics and an empty state. Chromium injects the payload before page scripts and blocks HTTP requests.

[Fixtures](realdata/screens.py) use real GLEIF legal entity names; owners, stages, amounts and dates are synthetic. **Feedback:** long names/labels, hard numbers (large, string, zero, negative, missing), empty pipeline and many deals. **Held out:** Chinese/Japanese/Hebrew names, missing fields, one deal and markup-like names. Eight non-sample situations × desktop (1280×800), tablet (768×1024) and phone (375×812) give 24 scored cells; the sample is also rendered at each size.

Before each edit the model predicts rule–device pairs; precision, recall and F1 compare prediction and measured sets across all non-sample cells. **Tickets** gets checker complaints from feedback situations only; **self** gets its own predictions; **blind** gets only a generic robustness request. Held-out survival tests transfer to situations not disclosed in tickets. Edits default to at most five rounds, stopping early when clean.

## Checker: layout and runtime

[Browser predicates](realdata/audit.js) use CSS pixels. $B$ encloses the client rects of a text leaf’s contents (retain rects with width and height $>0.5$); $S$ intersects $B$ axis-wise with non-visible-overflow boxes, starting at the leaf, up to eight levels before body. Hidden ancestors and recognized screen-reader-only clipping are skipped. Write $l,r,b,w,h$ for left, right, bottom, width and height, and $V=\texttt{innerWidth}$.

- **Page sideways:** root `scrollWidth > V + 1`.
- **Cut off:** take the first of up to six boxes (leaf included, before body) with `scrollWidth > clientWidth + 1` or `scrollHeight > clientHeight + 1` on an axis whose overflow is neither visible, auto nor scroll. Flag if $B_r>E_r+1$, $B_b>E_b+1$, or $E$ is the leaf, unless the selected title contains the first 200 characters of the trimmed text.
- **Spill:** for the nearest painted ancestor $E$ (first five, before body: background alpha $>0.01$, horizontal border widths sum $>0$, or shadow), flag if $E_w>0$ and $(S_r>E_r+2\ \text{or}\ S_l<E_l-2)$.
- **Off-screen:** $S_w>1$ and $(S_r>V+2\ \text{or}\ S_l<-2)$, unless an ancestor before body scrolls horizontally (auto/scroll and `scrollWidth > clientWidth`). Cutoff, spill and off-screen are mutually exclusive per leaf in that order.
- **Overlap:** for non-nested leaves with shown dimensions $>1$, flag if both dimensions of $S_A\cap S_B$ exceed 4 px, not merely if intersection area is positive. At most 25 reports, one match per leading leaf.
- **Small text:** font size $f<11$. **Low contrast:** $(L_{\max}+0.05)/(L_{\min}+0.05)<\tau$, with $\tau=3$ for $f\ge24$ or $(f\ge18.66\ \text{and weight}\ge700)$ using parsed integer weight, and $\tau=4.5$ otherwise. Relative luminance $L=0.2126g(R)+0.7152g(G)+0.0722g(B)$, where $x=c/255$ and $g(c)=x/12.92$ for $x\le0.03928$, otherwise $((x+0.055)/1.055)^{2.4}$. Requires parseable foreground alpha ≥0.99; use the first parseable background alpha ≥0.99 or default to white, skipping contrast on intervening images or alpha in (0.01, 0.99).
- **Broken value:** text matches `\b(undefined|NaN|Invalid Date)\b|\[object Object\]|(^|[\s:])null($|[\s,])`.
- **Script error:** page exception (up to three) or a load/audit exception (15 s load timeout). **Too slow:** elapsed through load and settling minus the nominal 250 ms wait $>4000$ ms, excluding audit time.

## Checker: business truth

[Grader](realdata/grader.py) compares against `expect(data)`. Rows/metrics/empty markers qualify if display ≠ none, visibility ≠ hidden, opacity $>0.05$ and box dimensions $>0$. Let $I$ be first-occurrence known IDs in DOM order and $O$ expected IDs sorted by descending coerced amount, missing last, ID breaking ties.

- **Missing row:** $N\setminus I\ne\varnothing$, where $N$ is all expected IDs for at most 60 deals, otherwise the first $\min(n,20)$ from $O$; also flag fewer than that minimum in large lists. **Wrong order:** $I\ne O[:|I|]$ (the grader also compares against $O$ filtered to $I$).
- **Wrong or hidden value:** for any $i\in I$, expected company or nonempty owner is not a substring of normalized first-row text, or the formatted amount fails token matching (em dash substring for missing amount). **Wrong summary:** expected metric key absent or its value fails token matching against the formatted sum or count (plain or grouped), or substring matching against the largest deal’s company when applicable. Token matching guards numeric boundaries and accepts Unicode minus and accounting parentheses. Base readback uses normalized `innerText`, not glyph visibility.
- **No empty state:** $n=0$ and qualifying marker count $=0$. **Markup injected:** the fixture sentinel's Boolean value equals true, not a general injection scan.

**Newer checker only** ([branch](https://github.com/chiaraluey/Frontier-AI-hackathon/tree/devin/1796498501-inner-scroll-check)): mobile/touch contexts for widths $<1024$; $V=\texttt{root.clientWidth}$ (fallback `innerWidth`); **page shrunk to fit** if $V>\texttt{screen.width}+1$. When a row intersects the DOM ancestry of a horizontal overflow container (`overflowX != visible` and `scrollWidth > clientWidth + 1`), row truth readback keeps visible text-node strings only when their horizontal range, intersected with overflow-clipping boxes before body, retains width $>1$. It drops fully hidden columns, not individual clipped glyphs; metrics are unchanged.

## Breaking point

Proposed one-axis stress sweep: name length **10–300 characters**, amount **3–15 digits**, deal count **1–5000**, viewport width **1280–320 px**. Freeze HTML and other inputs at each axis baseline. At load $x$, a break is $(R_x\setminus R_0)\ne\varnothing$ or $T_x\ne\varnothing$, with $R$ layout/runtime rule sets and $T$ truth failures. Report yield (fraction of pages unbroken at each load) and each page’s first observed break. No sweep results are claimed here.

<!-- STRESS TABLE -->

## Validity and pilot results

[Tests](tests/test_realdata.py) pair nine planted layout/runtime defects with clean twins and probe truth, ellipsis and screen-reader-only captions. The [blind hand audit](results/checker_audit/AUDIT.md) reports 17/24 raw agreement (6 both flag, 11 both pass). Threshold/runtime discrepancies, a corrected caption false alarm, and an inner-scroll miss motivate separating visual and code judgments. One reviewer and a balanced convenience sample do not establish accuracy. Chromium geometry is heuristic, not aesthetic judgment, a full WCAG audit, or verification of every field (e.g., stage/date).

Survival is the fraction of non-sample cells with neither kind of failure. Both [robust](results/design/pipeline_robust/summary.json) and [fragile](results/design/pipeline_fragile/summary.json) references pass desktop sample; survival is **24/24 vs 1/24**, with **0 vs 98** rule–cell failures.

[Stored pilot summaries](results/design), aggregated by [the server leaderboard](app/leaderboard.py), exclude references, pasted and incomplete runs:

| Model / condition | Runs | Mean survival, first → final | Final held-out mean |
|---|---:|---:|---:|
| Ergo 1.0 / tickets | 2 | 0% → 100% | 100% |
| GPT-5.2 / tickets | 2 | 25% → 60.5% | 62.5% |
| GPT-5.2 / self | 1 | 25% → 50% | 66.7% |
| GPT-5.2 / blind | 1 | 25% → 20.8% | 25% |

Muse Spark has no completed leaderboard run. These differences are descriptive: one screen, few runs and incomplete condition coverage; no causal ranking or newer-checker rerun is claimed.

## Related work

[Design Arena](https://www.designarena.ai/about) measures blind preference; [AIMAC](https://aimac.ai/) audits accessibility with axe-core. [WebCompat](https://arxiv.org/abs/2608.12518) varies browser/device: Guo et al. (2026) report compatibility issues on 68% of generated pages, most commonly viewport shrink-to-fit. Margin varies customer data as well as width and checks revenue facts. [FigmaBench](https://aclanthology.org/2026.findings-emnlp.2342/) evaluates design handoff and responsiveness; [WebRenderBench](https://huggingface.co/datasets/aleversn/WebRenderBench) measures render fidelity. Margin has no target screenshot. [FronTalk](https://frontalk-benchmark.github.io/) benchmarks iterative multimodal instructions; [UICrit](https://github.com/google-research-datasets/uicrit) collects human critiques. Margin derives repair tickets from measured failures and scores transfer separately.

## Rerun

Use Python 3.10+, Chromium and CJK fonts (`fonts-noto-cjk` on Ubuntu). Grade serially to avoid timing artifacts.

```sh
python -m pip install playwright pytest
python -m playwright install chromium
python -m pytest tests -q
python run_design.py --ref fragile --out results/local-design
python run_design.py --ref robust --out results/local-design
python app/server.py  # http://localhost:8765
```

For model runs use `python run_design.py --provider gateway --model <id> --condition tickets` (`AI_GATEWAY_API_KEY`), or `--provider openai` (`OPENAI_API_KEY`). Use `--start <same.html>` across conditions. HTML, cell measurements and summaries are saved per run. Set `RESULTS_DIR=results/local-design` when starting the viewer to inspect local reference reruns instead of the stored pilot.

[Modal](modal_gptoss.py): install the Modal CLI and deploy with `VLLM_API_KEY` set to a random secret: `modal deploy modal_gptoss.py`. Set `MODAL_LLM_URL` to the returned endpoint without `/v1` and `MODAL_LLM_KEY` to the same secret. Run `python run_design.py --provider modal --model openai/gpt-oss-120b`; the separate BuildQuote revenue eval uses `python run_eval.py --provider modal --model openai/gpt-oss-120b`. Its offline baselines are `python run_eval.py --baseline oracle` and `--baseline base_house_only`.

## Margin Physical (CAD extension)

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

For the hook and truss, `E(T) = kE₀` and `σ_yield(T) = kσ_yield,0`, with illustrative factors `k = 1.00, 0.60, 0.25` at 20, 40, and 60 °C. The unfavorable layer direction halves effective yield, not stiffness. For fully reversed cyclic loads, require stress amplitude `σ_a = (σ_max − σ_min)/2 ≤ 0.3σ_yield(T)` with the orientation correction applied to yield if relevant. These are deterministic screening assumptions, not measured properties of a specific PLA filament, joint, or finished print.

Print checks: hook web thickness takes the shortest material interval over orthogonal cuts every 0.25 mm and the extrusion width (need ≥1.2 mm). A reentrant hook vertex is flagged when its void opening is ≤60°, equivalent to a signed turn ≤−120° (`atan2(cross, dot)` on a counterclockwise outline). The stand prints upright: a down-facing segment away from the bed is flagged when its angle from vertical `atan2(|Δx|, |Δz|)` exceeds 45°. These are profile checks; they do not approximate fillet stress concentrations or slicer-specific bridges and supports.
