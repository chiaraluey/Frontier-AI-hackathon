# Margin — Design × Revenue

**Pitch:** Margin crash-tests AI-designed sales dashboards with messy customer data to catch hidden deals and incorrect pipeline totals before they mislead a revenue team.

## Abstract

Margin tests whether an AI-designed sales pipeline dashboard still works when the customer opens it. The model starts with tidy sample deals, then Chromium loads the same dashboard with multilingual legal names, extreme and missing amounts, and pipelines ranging from empty to crowded. On different screens, the checker measures whether text stays readable and whether the dashboard preserves business facts: the right deals, amounts, order, and total. A dashboard that looks finished but hides an amount can mislead a revenue team. Models revise their own designs using measured client tickets, their own predictions, or a generic request; separate scenarios test whether fixes transfer. Planted defects, clean controls, repeat renders, and a blind human spot check show what the checker catches and misses. A small Modal pilot tests checker-guided selection among generated candidates, with mixed held-out results. No weights were updated. Margin evaluates resilience, not visual taste or full accessibility compliance.

## 1.0 Introduction

A screenshot can look polished and still conceal the amount column, omit a large deal, or show a pipeline total that disagrees with the CRM. A rep can overlook their largest opportunity; a sales lead can forecast from the wrong number. **Tally & Rule**, our fictional design studio, sells screens that hold up under customer data, not just screens that look finished in a demo. The only implemented Margin screen is the sales pipeline dashboard.

[Contra Labs’ *Human Creativity Benchmark* (April 2026)](https://contralabs.com/research/human-creativity-benchmark) distinguishes convergence, where experts agree on practices such as prompt adherence, usability, legibility, layout and technical correctness, from divergence, where judgments depend on taste. Margin automates the checkable part of that convergent axis: deterministic tests can run at scale on realistic data and device conditions. It deliberately does not score taste.

## 2.0 Methodology

### Benchmark design

- **Start with a tidy brief.** The designer receives **8 presorted deals** and returns self-contained HTML. The checker injects `window.__DATA__` before page scripts run and blocks HTTP requests. The contract requires row IDs, named metrics and an empty-state marker ([`realdata/screens.py`](realdata/screens.py), `CONTRACT`, `pipeline_datasets`; [`realdata/grader.py`](realdata/grader.py), `inject`, `audit_cell`).
- **Change the load, not the design.** The **1,400** real legal-entity names come from GLEIF; amounts, owners, stages and dates are synthetic ([`realdata/data/gleif_names.json`](realdata/data/gleif_names.json), `names`; [`realdata/screens.py`](realdata/screens.py), `pipeline_datasets`). Feedback uses long names and labels, extreme/string/zero/negative/missing amounts, an empty pipeline and the **1,400-deal** list. Held out: Chinese, Japanese and Hebrew names, missing fields, a single deal and a markup-like name with an execution canary.
- **Cross the data with viewport conditions.** The original suite crosses **8** non-sample situations with **3** viewports: desktop **1280 × 800**, tablet **768 × 1024**, and phone **375 × 812** CSS px. That is **24** scored cells, **12** feedback and **12** held out; sample renders are additional. **v2** adds a **320 × 568** phone, a **200%** zoom proxy (**640 × 400** CSS px with **2×** device pixel ratio, not literal browser zoom), and a WCAG text-spacing override. New held-out data include unbroken strings, emoji, duplicate names and amount ties, a **5,000-deal** list and irregular whitespace. That yields **78** non-sample cells, **54** held out ([`realdata/screens.py`](realdata/screens.py), `SUITES`, `RENDER_OPTIONS`, `FEEDBACK`, `HELDOUT_V2`, `pipeline_datasets`).
- **Revise and retest.** Before each edit the model predicts rule–device pairs. **Tickets** receives checker complaints from the feedback split only; **self** receives its own predictions; **blind** gets a generic request to make the design more robust. The runner regrades each revision, stopping when clean or after **5** revisions by default. Use the same initial HTML across conditions for a paired comparison. Held-out measurements never enter the client tickets ([`run_design.py`](run_design.py), `main`, `tickets`).

### What Margin measures

**Geometry, accessibility and runtime.** In [`realdata/audit.js`](realdata/audit.js), let `V = root.clientWidth || innerWidth`, `B` be the union bounding box of a text leaf’s nontrivial client rects and `S` the box after intersection with clipping ancestors.

| Rule family | Implemented predicate |
|---|---|
| Page width | Sideways scroll if `root.scrollWidth > V + 1`; shrink-to-fit if `V > screen.width + 1`. |
| Clipping, spill and off-screen text | Inspect the first ancestor (including the leaf) with non-scrollable clipping overflow greater than **1 px**. Flag cutoff if the leaf itself clips or `B` passes that box’s right/bottom by more than **1 px**, unless the selected title contains the first **200** characters of trimmed text. Otherwise flag spill if `S` extends past the nearest painted ancestor horizontally by more than **2 px**; flag off-screen if its shown width exceeds **1 px** and it extends past the viewport horizontally by more than **2 px**, unless a horizontal scrolling ancestor exists. |
| Overlap | For non-nested text leaves, both dimensions of the intersection of their shown boxes must exceed **4 px**. |
| Text and contrast | Flag size below **11 px**. Contrast is `(max(L_fg,L_bg)+0.05)/(min(L_fg,L_bg)+0.05)`, where `L = 0.2126 R_lin + 0.7152 G_lin + 0.0722 B_lin`; linearized sRGB uses `x/12.92` when `x ≤ 0.03928`, otherwise `((x+0.055)/1.055)^2.4` for `x = channel/255`. Flag ratios below **4.5:1**, or **3:1** for text at least **24 px** or at least **18.66 px** with parsed weight at least **700**. The checker skips contrast when it cannot resolve a solid color pair. |
| Controls (v2 scoring) | For `V < 1024` CSS px, flag a checked visible target if width or height is below **24 px**, with an exemption for links in running text. A separate heuristic flags visible buttons, inputs and selects with no supported label or name source. |
| Runtime | Flag broken-value tokens and script errors. Flag `too-slow` if elapsed load and settling time minus the nominal **250 ms** wait exceeds **4,000 ms**, before the audit itself ([`realdata/grader.py`](realdata/grader.py), `audit_cell`; token test in [`realdata/audit.js`](realdata/audit.js)). |

**Business truth.** The oracle coerces numeric strings and truncates numeric amounts to integers; missing values aren’t summed. It checks `total_pipeline = sum(coerced nonmissing amounts)`, `deal_count = len(deals)`, and `largest_deal = company of the first ranked deal` if that deal has an amount. Ranking is descending by amount, missing last, then ascending by ID. The observed sequence of distinct known row IDs must match the expected prefix of the same length. For at most **60** deals the grader requires every ID; for larger lists it requires at least the top **20**. For observed rows, normalized text must contain the company, the owner when present, and the formatted amount as a full token (or an em dash when missing). Empty data must render a marked empty state, and the fixture-specific execution canary must stay false. The grader uses DOM visibility and horizontal-clipping readback for rows affected by inner overflow, not glyph-level recognition ([`realdata/screens.py`](realdata/screens.py), `num`, `pipeline_expect`, `has_amount`; [`realdata/grader.py`](realdata/grader.py), `truth_problems`; [`realdata/audit.js`](realdata/audit.js), `shownText`).

**Scoring.** For each non-sample cell `c`, let `L_c` and `T_c` be its distinct layout/runtime and truth rule sets. A cell survives only when both sets are empty.

- `real_data_survival = count(c: L_c ∪ T_c = ∅) / count(c)`; layout-only and truth-only survival use the corresponding set. Split survival uses the same fraction within feedback or held out. `problems_remaining = sum_c (|L_c| + |T_c|)`, counting rule–cell occurrences, not all individual defects. The separately named `survives_real_data` only requires no new rules compared with the sample on that device. **v2**'s `suite_survival` and `heldout_survival_v2` exclude `too-slow` from the clean-cell predicate, but the raw rule is retained.
- For prediction, let `P` be distinct predicted rule–device pairs and `A` the pairs observed across all non-sample cells. Precision is `|P ∩ A| / |P|` (empty prediction: **0**); recall is `|P ∩ A| / |A|` (empty actual set: **1**); `F1 = 2 × precision × recall / (precision + recall)` (zero denominator: **0**). Scores are rounded to **3** decimal places. Across edits, fixes and regressions are set differences on (situation, device, rule) triples ([`realdata/grader.py`](realdata/grader.py), `summarize`, `score_predictions`; [`run_design.py`](run_design.py), `split_survival`, `triples`, `measure`).

## 3.0 What we found

### Checker validity

- **Planted defects:** The published validity artifact shows **9** planted layout/runtime rules triggered as intended, with clean desktop and phone twins. The tests also probe truth, full-text titles, intentionally clipped screen-reader captions and newer control heuristics ([`app/validity.json`](app/validity.json), `planted`; [`tests/test_realdata.py`](tests/test_realdata.py)).
- **Repeatability:** **3** stored HTML designs were regraded **twice** each. All **81** cell-level layout/truth records (**27** per design, including sample) matched across repeat grades and against stored results after excluding `too-slow`. This checks repeatability on those inputs, not correctness in general ([`app/validity.json`](app/validity.json), `retest`; [`app/make_validity.py`](app/make_validity.py), `comparable`, `retest`).
- **Blind spot check:** Raw human/checker agreement was **17/24** views: **6** both flagged, **11** both passed, **6** checker only, **1** human only. Some disagreements were threshold or script-error flags a screenshot reviewer could not see. The review found an intentionally hidden-caption false alarm and a miss for a money column behind inner scroll; the current code has targeted checks for those patterns. This older audit used a balanced convenience sample and a single reviewer, not a population accuracy estimate ([`results/checker_audit/AUDIT.md`](results/checker_audit/AUDIT.md); [`realdata/audit.js`](realdata/audit.js); [`tests/test_realdata.py`](tests/test_realdata.py)).
- **Reference separation:** Both hand-built references have a clean desktop sample. On the original non-sample grid, robust survived **24/24** cells with **0** rule–cell failures; fragile survived **1/24** with **98** failures ([robust `round_0.json`](results/design/pipeline_robust/round_0.json); [fragile `round_0.json`](results/design/pipeline_fragile/round_0.json)).

### Original-suite pilot

Per-condition means of run-level scores, using completed leaderboard runs only. The aggregation excludes references, pasted designs and summaries explicitly marked incomplete ([`app/leaderboard.py`](app/leaderboard.py), `leaderboard`).

| Model / condition | Pilot runs | Mean survival, first → final | Final held-out mean | Source summaries |
|---|---:|---:|---:|---|
| Ergo 1.0 / tickets | 2 | 0% → 100% | 100% | [run 1](results/design/pipeline_amazon_ergo-1.0__tickets__run1/summary.json), [run 2](results/design/pipeline_amazon_ergo-1.0__tickets__run2/summary.json) |
| GPT-5.2 / tickets | 2 | 25.0% → 60.5% | 62.5% | [run 1](results/design/pipeline_openai_gpt-5.2__tickets__run1/summary.json), [run 2](results/design/pipeline_openai_gpt-5.2__tickets__run2/summary.json) |
| GPT-5.2 / self | 1 | 25.0% → 50.0% | 66.7% | [run 1](results/design/pipeline_openai_gpt-5.2__self__run1/summary.json) |
| GPT-5.2 / blind | 1 | 25.0% → 20.8% | 25.0% | [run 1](results/design/pipeline_openai_gpt-5.2__blind__run1/summary.json) |

These are descriptive pilot results, not a causal ranking of models or feedback conditions. The repo also includes an exploratory one-axis [stress sweep](results/stress/SUMMARY.md): a break means a new layout rule relative to the axis baseline or any truth failure, ignoring `too-slow`. Its reported yield is the tested level just before the first break, null if the first level breaks, or the maximum tested level if none break—not a survival percentage ([`realdata/stress.py`](realdata/stress.py), `measure_axis`).

### Training signal — Modal best-of-N pilot

The checker selects an HTML candidate, not a new set of weights. In each batch, ranking maximizes feedback survival, then prefers a clean sample across devices, fewer sample-plus-feedback rule–cell failures, and finally the earliest candidate. Selection excludes `too-slow` and never uses held-out scores. The first candidate is the single-try baseline; the held-out oracle picks the maximum retrospectively and is not available at selection time ([`bestofn.py`](bestofn.py), `survival`, `sample_clean`, `problems_in`, `main`; [`app/index.html`](app/index.html), “Training signal”).

| Model | Pilot batches × generated candidates | First try | Candidate mean | Checker pick | Held-out oracle | Source |
|---|---:|---:|---:|---:|---:|---|
| gpt-oss-20b | 1 × 8 | 50.0% | 32.3% | 75.0% | 75.0% | [`summary.json`](results/bestofn/openai_gpt-oss-20b/summary.json) |
| gpt-oss-120b | 1 × 8 | 100.0% | 59.4% | 50.0% | 100.0% | [`summary.json`](results/bestofn/openai_gpt-oss-120b/summary.json) |

The selector beat the first try for the smaller model but lost to it for the larger model; the larger model’s pick also scored below its candidate mean. This is mixed evidence for the checker as a selection signal. **No fine-tuning or other weight updates were performed.**

## 4.0 Limitations

- A single pipeline screen and Chromium environment do not establish broad design quality, cross-browser behavior, screen-reader usability or WCAG compliance. Geometry, contrast and accessible names are heuristics; zoom is a rendering proxy.
- The data uses real names, not a real company’s deal book. The oracle does not verify every field (for example, stage and close date), every row of large lists, or general injection safety. Rule success is not proof that all data is visible or correct.
- Stored pilot runs are few and uneven across conditions. The validity spot check is not a calibrated error rate, and measured runtime can change with machine load. No causal revenue impact or general learning result was measured.

## 5.0 Implications

For Design, Margin can catch release-blocking failures that visual preference alone misses. For Revenue, it gives teams a concrete acceptance test: can a rep find the right deal and trust the total on their own device? A passing measurement complements design review; it does not replace it.

### Related work and moat

[Design Arena’s Office/PDF leaderboard](https://www.designarena.ai/leaderboard?tab=office&section=pdf) ranks designs by human pairwise preference using Elo on outputs shown with the prompt’s own content. [Contra HCB](https://contralabs.com/research/human-creativity-benchmark) explains why preference and agreement on best practices are different signals. Margin covers the **“pretty but wrong”** gap: a dashboard can win votes with the sample and still report a wrong total when the CRM changes.

1. **Unseen data, not just a new screenshot.** The **1,400** GLEIF legal names and adversarial fixtures exercise a taxonomy of geometry, accessibility, runtime and truth failures invisible in a screenshot of the tidy sample ([`realdata/data/gleif_names.json`](realdata/data/gleif_names.json); [`realdata/screens.py`](realdata/screens.py); [`realdata/grader.py`](realdata/grader.py)).
2. **A checker with measured evidence, no voting panel.** It caught **9/9** planted rules in the published fixture set, matched **81/81** cells on retest after excluding the timing rule, and agreed with a blind reviewer on **17/24** views. Reruns need Chromium, not another round of human votes, and visual polish alone cannot satisfy these predicates. Those figures describe the tested inputs, not universal accuracy ([`app/validity.json`](app/validity.json), `planted`, `retest`, `audit`; [`results/checker_audit/AUDIT.md`](results/checker_audit/AUDIT.md)).
3. **Business truth is an acceptance criterion.** A beautiful dashboard still fails if the top deals, visible amounts, ranking or pipeline total disagree with its input ([`realdata/grader.py`](realdata/grader.py), `truth_problems`; [`realdata/screens.py`](realdata/screens.py), `pipeline_expect`).
4. **Recursive editing with a transfer test.** A model revises its own page, but the original suite reserves **12** situation–device cells that never appear in tickets; a repair is tested beyond the complaint it was given ([`run_design.py`](run_design.py), `tickets`, `split_survival`; [`realdata/screens.py`](realdata/screens.py), `HELDOUT`, `VIEWPORTS`).
5. **A reward signal we can test.** With **8** candidates per pilot batch, checker selection improved held-out survival from **50% to 75%** for gpt-oss-20b, but dropped it from **100% to 50%** for gpt-oss-120b versus the first try. The result motivates testing better selectors and, only after stronger replication, fine-tuning as a future experiment ([20b summary](results/bestofn/openai_gpt-oss-20b/summary.json); [120b summary](results/bestofn/openai_gpt-oss-120b/summary.json)).

## 6.0 Future research

Run more paired seeds across feedback conditions, publish the expanded-suite and Valkyrie results, and broaden the blinded audit across reviewers and browsers. Test checker-guided selection on fresh batches with the held-out split kept fixed and undisclosed before drawing a learning conclusion.

**Sealed batches (planned).** Inspired by [First Proof](https://1stproof.org/), an independent AI-for-math benchmark that releases dated problem batches, withholds solutions until after evaluation, and publishes an ethics and independence statement, Margin will release new held-out situations in dated batches. The checker stays public, but each batch’s generators and expected values stay sealed until models have been run, then are published. That reduces contamination risk: models cannot train on the unreleased test through public access before evaluation.

**Independence.** Tally & Rule is fictional and has no model-vendor funding; every reported benchmark number is traceable to saved artifacts or source code in the repo.

**Cite as:** Tally & Rule. (2026). *Margin: Do AI-Designed Revenue Interfaces Survive Real Customer Data?* Frontier AI Evals Hackathon, Design × Revenue. [GitHub repository](https://github.com/chiaraluey/Frontier-AI-hackathon). Title and year: [site citation in `app/index.html`](app/index.html).

## Appendix

### Valkyrie packaging — runs pending

Submission configuration supplied for Valkyrie: dataset **`margin/pipeline`**, agent **`margin-designer`**, **13 planned tasks**. The benchmark code defines **13** non-sample v2 situations ([`realdata/screens.py`](realdata/screens.py), `pipeline_datasets`), but there is no checked-in Valkyrie manifest or run export to verify platform registration or mapping.

| Dataset | Agent | Run ID / link | Completed tasks | Platform score |
|---|---|---|---|---|
| `margin/pipeline` | `margin-designer` | **TBD — add after Valkyrie run** | TBD | TBD |

### Reproduce

From the repo root, install Playwright, Chromium and CJK fonts (for example `fonts-noto-cjk` on Ubuntu), and grade serially to limit timing noise ([`README.md`](README.md), “Rerun”; [`bestofn.py`](bestofn.py)).

```sh
python -m pip install playwright pytest
python -m playwright install chromium
python -m pytest tests -q
python run_design.py --ref fragile --out results/local-design
python run_design.py --ref robust --out results/local-design
RESULTS_DIR=results/local-design python app/server.py
```

With `AI_GATEWAY_API_KEY` set, generate a fresh seed design. For expanded-suite scoring on stored designs, use the standalone regrader ([`run_design.py`](run_design.py), `main`; [`realdata/regrade_v2.py`](realdata/regrade_v2.py), `main`).

```sh
python run_design.py --provider gateway --model '<model-id>' \
  --rounds 0 --out results/local-design
python -m realdata.regrade_v2
```

For a paired recursive run, the runner exposes `--condition tickets|self|blind` and `--start path/to/first.html`. On this revision, automated edits of a failing page are blocked: the prediction menu looks up every `PROBLEMS` entry in `MEANING`, but newer rule names are missing from that dictionary. The initial design, reference grades and stored pilot artifacts do not rely on that lookup ([`run_design.py`](run_design.py), `MEANING`, `main`; [`realdata/grader.py`](realdata/grader.py), `PROBLEMS`).

For a fresh Modal selection batch, configure a Modal endpoint using [`modal_gptoss.py`](modal_gptoss.py), set `MODAL_LLM_URL` (without `/v1`) and `MODAL_LLM_KEY` for the corresponding model endpoint, and use a fresh output directory to avoid reusing saved candidates and grades ([`run_eval.py`](run_eval.py), `PROVIDERS`; [`bestofn.py`](bestofn.py), `main`; model IDs and sampling settings in the linked pilot summaries).

```sh
python bestofn.py --provider modal --model openai/gpt-oss-20b \
  --n 8 --temperature 1.0 --out results/local-bestofn
# Repeat with the endpoint for openai/gpt-oss-120b and that model ID.
```

### Links

[Live benchmark](https://crash-test-ten.vercel.app) · [Design viewer](https://crash-test-ten.vercel.app/viewer.html) · [Checker validity](https://crash-test-ten.vercel.app/validity.html) · [GitHub repo](https://github.com/chiaraluey/Frontier-AI-hackathon) · [Frontier AI Evals](https://portal.frontieraievals.com)

### Demo video — 60-second narration

**Show sample, then swap data on the same tablet.**

> This pipeline dashboard looks ready to ship. Now swap in real legal entity names. Same design, same tablet: the amount disappears. That is not just a layout bug. It can change which deal a rep calls next.

**Show the grader grid and a repair ticket.**

> Margin is a crash test for AI-designed revenue screens. At our fictional studio, Tally and Rule, the model starts with tidy deals. Chromium swaps in long names, missing amounts, and crowded pipelines. The checker asks: Can you read it? Are the right deals visible? Does the total add up?

**Show an edit, held-out results, and the Modal panel.**

> We turn measured failures into client tickets. Then we grade the revision on situations the designer never saw. With Modal, we also let the checker choose among generated designs. It helped one model and hurt another compared with the first try. No retraining. The takeaway: don't just judge the demo. Test the dashboard your customer will actually open.
