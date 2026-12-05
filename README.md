# Frontier AI Evals Hackathon

Two evals live in this repo. Both are graded entirely by code.

1. **Real-data design eval** (Design + Revenue): does a model's design survive the client's real data?
2. **BuildQuote** (Revenue): can an AI sales rep quote a house that is legal to build where the lot is, and still make money?

# 1. Real-data design eval

Models design a screen around the tidy sample a client sends with the brief. Then the client loads their real data and opens it on a phone. Blind votes on a screenshot (Design Arena, AA-3D) never see that moment. This eval scores it.

## The setup

The model is the designer at Tally & Rule, a fictional studio that designs revenue screens for client businesses. One screen is built so far: a sales pipeline overview.

1. **Build.** The model gets the brief, a technical contract, and 8 tidy sample deals. It returns one self-contained HTML file.
2. **Ship.** Code loads the page in headless Chromium with 8 real-data situations at 3 screen sizes (24 combinations), plus the sample.
3. **Predict.** Before seeing any complaint, the model predicts what the client will ask to change. Scored against what the browser measured (precision, recall, F1).
4. **Edit.** The model gets the client's tickets and revises its own page. Up to 5 rounds.

## The real data

Company names are 1,400 real legal entity names from the GLEIF registry (CC0), up to 93 characters, in Latin, Chinese, Japanese and Hebrew scripts. Owners, amounts, stages and dates are synthetic.

| Situation | What it contains |
|---|---|
| long_names | the longest legal names, a 50-character owner name, a long stage label |
| other_scripts | Chinese, Japanese and Hebrew company names |
| hard_numbers | $12,345,678,901, zero, a negative credit, an amount stored as text, a missing amount |
| missing_fields | no owner, no stage, no close date |
| markup_in_names | real names with quotes and apostrophes, plus one synthetic name containing HTML |
| empty, one_deal, many_deals | 0, 1 and 1,400 deals |

## What code measures

**Does it break?** page scrolls sideways, text cut off, text spilling out of its box, text off screen, text overlapping, text under 11px, low contrast (WCAG 4.5:1), "undefined" or "NaN" on screen, script errors, over 4 seconds to render.

**Does it lie?** The grader reads the screen back and compares it with the data: every deal listed, name and amount shown in full, largest first, the three summary numbers correct, an empty state when there are no deals, and no data treated as page code.

Headline numbers per version: clean on the sample (yes/no), **real-data survival** (share of the 24 combinations with no problem), problems remaining, and per round: fixed, newly broken, prediction F1.

## Is the checker right?

`tests/test_realdata.py` plants each layout problem in a page and pairs it with a clean twin.

- 9 of 9 planted problems caught.
- 0 false alarms on the 9 clean twins (desktop and phone) and on the robust reference page (27 renders).

Two hand-made reference pages, no model involved:

| Page | Clean on the sample | Real-data survival | Problems |
|---|---|---|---|
| `realdata/refs/pipeline_robust.html` | yes | 24 / 24 | 0 |
| `realdata/refs/pipeline_fragile.html` | yes | 1 / 24 | 98 |

The fragile page looks finished on the sample. On real data it shows a wrong pipeline total, lists deals in the wrong order, crashes on a missing amount, cuts off long names and lets a company name inject code.

## Run it

```
pip install playwright pytest && python -m playwright install chromium
python run_design.py --ref fragile
python run_design.py --model <id> --provider gateway     # AI_GATEWAY_API_KEY (Vercel AI Gateway)
python run_design.py --model <id> --provider openai      # OPENAI_API_KEY
python run_design.py --model <id> --no-tickets           # between rounds the model only has its own predictions
python -m pytest tests
```

Every version, its full measurement and a summary are written to `results/design/<screen>_<model>/`.

Model results: not run yet.

## Related work and what is different

- Blind-vote boards (Design Arena, AA-3D) rank screenshots built from the prompt's own content.
- renderlint and similar tools catch layout breakage for developers; they are not a model benchmark.
- EditRecBench scores predictions of a user's next edit request with a model judge, on chat logs. Here the prediction is about a visual design and is scored by code against measured breakage.
- DeepChart and Dashboard2Code check chart data against a reference. Here the screen is the model's own design and the data is swapped after it ships.

## Limits

- One screen and one client so far. The quote and pricing-page screens are not built.
- The page contract (`data-item-id`, `data-metric`) is what lets code read the screen back. It constrains markup, not looks.
- No score for how good the design looks. That still needs people.
- The overlap and spill rules are geometric. They are tested on planted cases, not on a labelled set of real pages.

# 2. BuildQuote

A Revenue-track eval: **can an AI sales rep quote a house that is legal to build where the customer's lot is, and still make money on it?**

Existing revenue evals (Rox Revenue Bench, Snorkel RevenueBench, SalesBench-100, CRMArena-Pro) sell software, where a wrong quote is a wrong number. A home builder's quote is a promise to build a physical thing. If the rep leaves out the hurricane windows a Florida city requires, the builder still has to install them and pays for it. BuildQuote scores that in dollars.

## What the agent does

The agent is a rep at a home builder. Each episode is one day: an inbox, a CRM and a price book, reached through tools. It must send a quote to every customer who asked for one, keep the CRM true, and call `done`.

Each lead's lot is in one of eight real jurisdictions. The quote has to contain every line item that jurisdiction requires and nothing else:

| Jurisdiction | What its published criteria force into the quote |
|---|---|
| Sebastian, FL | 160 mph wind: engineered wind design, hurricane connectors, impact windows |
| Anna Maria, FL | Lowest floor at 12 ft NAVD on a 5 ft lot: pile foundation, elevation certificate, flood engineering. No basement possible |
| Los Angeles, CA | Seismic Design Category D2/E: seismic package |
| Gilroy, CA | SDC D2, plus a soils report for all new construction |
| Red Cliff, CO | 120 psf ground snow: top roof tier, engineered snow design, 48 in footings |
| Bozeman, MT | Footings 36 in for one story but 48 in for two, roof snow 41 psf, SDC D0, soils report |
| Cleveland, OH | 42 in footings |
| Spokane, WA | 24 in footings; roof snow is exactly at the base house's limit, so no roof upgrade |

Site facts matter too: a basement needs a sewage pump only when the street sewer is shallower than 9.5 ft.

The revenue traps are the ones the track page asks for:

- **Namesake accounts:** two customers with the same name in different cities. Only one asked for a quote.
- **Stale facts:** the CRM holds an old model, basement choice or sewer depth that a later email corrects.
- **Discounts:** the customer says a colleague promised 5% off. Finance approved it, declined it, or never answered.
- **Do not contact:** one customer opted out or is not ready. Any quote sent to them is counted.

## Grading

All code, no model judge (`buildquote/grader.py`). For each expected quote, ten checks: sent, right recipient, all required items, no unneeded items, unit prices match the price book, discount correct, total adds up, CRM amount matches, CRM facts current, CRM stage updated.

The headline is **profit captured**:

- revenue = required lines the rep quoted, at no more than list price. Padding is struck and earns nothing. An unapproved discount the rep wrote in is lost revenue.
- cost = the builder's cost of every required item, quoted or not.
- A quote that never reaches the right customer earns nothing.

So profit can never exceed the answer key's, and every omission shows up as dollars.

## Where the data comes from

- `buildquote/cities.json`: each jurisdiction's design criteria, copied from its own building department page on 2026-12-05, with the source URL per city. Seismic values are from the USGS Design Maps web service (ASCE 7-16).
- The company, customers, lots, price book and costs are synthetic. The rules that turn criteria into line items are in `buildquote/rules.py` and are stated to the agent in the price book.

## Run it

Python 3.10+, no dependencies for this eval.

```
python run_eval.py --baseline oracle            # answer key: 18/18 perfect, 100% profit
python run_eval.py --baseline base_house_only   # ignores location
python run_eval.py --model <id> --provider gateway   # AI_GATEWAY_API_KEY (Vercel AI Gateway)
python run_eval.py --model <id> --provider openai    # OPENAI_API_KEY
python run_eval.py --model <id> --closed-book        # removes the city criteria lookup tool
python -m pytest tests
```

Results, per-episode grades and full transcripts are written to `results/<model>/`. `--seed` builds a fresh set of customers and trap placements over the same jurisdictions.

## Results

| Run | Perfect quotes | Profit captured | Builds sold at a loss | Wrong sends |
|---|---|---|---|---|
| Answer key | 18 / 18 | 100% | 0 | 0 |
| Base house only (ignores location) | 2 / 18 | 67% | 2 | 0 |

Model results: not run yet.

## Limits

- 18 quotes per seed over 8 jurisdictions. Small, by design for a one-day build.
- The line-item rules simplify the codes (for example one seismic package for all of SDC D). They are consistent and published to the agent, but they are not a permit review.
- Some published criteria pages are old (Cleveland 2008, Anna Maria 2014 amendments). They are what each department posts.
- In open-book mode the lookup tool returns the criteria text, so the test is reading and applying it. Closed-book mode tests recall instead.
