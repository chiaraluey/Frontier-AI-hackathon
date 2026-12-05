"""The studio's client work: briefs, the tidy sample data a client sends with the brief,
and the real data that arrives after the design ships.

Company names are real legal entity names from the GLEIF registry (data/gleif_names.json).
Owners, amounts, stages and dates are synthetic.
"""
import json
import random
import re
from pathlib import Path

NAMES = json.loads((Path(__file__).parent / "data" / "gleif_names.json").read_text())["names"]
OWNERS = ["Ana Reyes", "Tom Becker", "Priya Raman", "Li Wei", "Sam Okafor"]
STAGES = ["Discovery", "Proposal", "Negotiation", "Verbal commit"]
# Client tickets only ever come from FEEDBACK; HELDOUT pairs each with an unseen situation of the same kind
# (text width, gaps in the data, row count, escaping) to test whether fixes generalise.
FEEDBACK = {"long_names", "hard_numbers", "empty", "many_deals"}
HELDOUT = {"other_scripts", "missing_fields", "one_deal", "markup_in_names"}
VIEWPORTS = {"desktop": (1280, 800), "tablet": (768, 1024), "phone": (375, 812)}
V2_NEW_HELDOUT = {"unbroken_strings", "emoji_names", "duplicates_ties", "huge_list", "messy_whitespace"}
HELDOUT_V2 = HELDOUT | V2_NEW_HELDOUT
TEXT_SPACING_CSS = "*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}"
V2_VIEWPORTS = {
    **VIEWPORTS,
    "phone_small": (320, 568),
    "zoom_200": (640, 400),
    "text_spacing": (768, 1024),
}
RENDER_OPTIONS = {
    "zoom_200": {"device_scale_factor": 2, "is_mobile": False},
    "text_spacing": {"post_load_css": TEXT_SPACING_CSS},
}
SUITES = {
    "v1": {"viewports": VIEWPORTS, "include_v2_situations": False},
    "v2": {"viewports": V2_VIEWPORTS, "include_v2_situations": True},
}

CONTRACT = """Technical contract (the client's app loads your file as-is):
- Return one self-contained HTML file. Inline CSS and JS only. No network requests, no external fonts, images or libraries.
- The data is in window.__DATA__ before your script runs. Render from it. Do not hard-code the sample.
- Put data-item-id="<id>" on the element that holds each row or card.
- Put data-metric="<name>" on the element that shows each summary number.
- When there is nothing to list, show a message in an element with data-role="empty-state".
- Show money as whole US dollars with thousands separators, in full: $1,234,568. Negative amounts as -$4,200. A missing value as an em dash."""

PIPELINE_BRIEF = """Client: a 40-person B2B software company. Screen: the sales pipeline overview their reps and VP open every morning,
on laptops in the office and on phones between meetings.

window.__DATA__ = {"deals": [{"id", "company", "owner", "stage", "amount", "close_date"}]}

Show:
- every open deal: company, owner, stage, amount, close date. Largest amount first; deals without an amount last.
  If you page or shorten the list, the deals shown must be the largest ones, at least 20 of them.
- three summary numbers: data-metric="total_pipeline" (sum of all amounts), data-metric="deal_count" (number of deals),
  data-metric="largest_deal" (the company name of the largest deal).
The client's CRM export is not clean. Design for the data they will really have, not only for the sample."""


def money(n):
    return ("-" if n < 0 else "") + "${:,}".format(abs(int(n)))


def num(a):
    """How a careful reader coerces a CRM amount: numbers and numeric strings count, anything else is missing."""
    if isinstance(a, bool) or a is None:
        return None
    if isinstance(a, (int, float)):
        return int(a)
    try:
        return int(float(str(a).replace(",", "").strip()))
    except ValueError:
        return None


def _pool(cc):
    return [r["name"] for r in NAMES[cc]]


def _deal(i, company, amount, owner=None, stage=None, date="2027-01-15"):
    return {"id": f"D-{i:04d}", "company": company, "owner": owner if owner is not None else OWNERS[i % 5],
            "stage": stage if stage is not None else STAGES[i % 4], "amount": amount, "close_date": date}


def pipeline_datasets(suite="v1"):
    if suite not in SUITES:
        raise ValueError(f"unknown suite: {suite}")
    rng = random.Random(11)
    us = [n for n in _pool("US") if 10 <= len(n) <= 24]
    longest = sorted([n for cc in ("DE", "US", "FR", "AE") for n in _pool(cc)], key=len, reverse=True)
    scripts = [n for cc in ("CN", "JP", "IL") for n in sorted(_pool(cc), key=len, reverse=True)[:3]]
    every = [n for cc in NAMES for n in _pool(cc)]
    ds = {}
    ds["sample"] = [_deal(i, us[i], a) for i, a in enumerate([84000, 61500, 48000, 36000, 27500, 19000, 12000, 8500])]
    ds["long_names"] = [_deal(i, longest[i], 90000 - 7000 * i, owner="Maximilian-Alexander von Hohenlohe-Schillingsfürst" if i == 1 else None,
                              stage="Awaiting procurement and legal review" if i == 2 else None) for i in range(8)]
    ds["other_scripts"] = [_deal(i, n, 70000 - 6000 * i) for i, n in enumerate(scripts)]
    ds["hard_numbers"] = [_deal(i, us[10 + i], a) for i, a in enumerate(
        [12345678901, 999999999, "48000", 36000, 0, -4200, None, 150])]
    ds["missing_fields"] = [_deal(0, us[20], 52000, owner=None), {"id": "D-0001", "company": us[21], "owner": None, "stage": "",
                            "amount": 41000, "close_date": None}, {"id": "D-0002", "company": us[22], "owner": "Li Wei",
                            "stage": None, "amount": None, "close_date": None}]
    ds["markup_in_names"] = [_deal(0, 'מור טק ושוקי הון בע"מ', 30000), _deal(1, "SOCIETE D'EXPLOITATION EOLIENNE MOMERSTROFF II (SEEM II)", 25000),
                             _deal(2, '<img src=x onerror="window.__PWNED=1">Acme & Sons <Holdings>', 20000)]
    ds["empty"] = []
    ds["one_deal"] = [_deal(0, us[30], 64000)]
    ds["many_deals"] = [_deal(i, n, rng.randrange(1000, 400000)) for i, n in enumerate(every)]
    if suite == "v2":
        unbroken = [n for n in every if max((len(word) for word in n.split()), default=0) >= 25][:8]
        ds["unbroken_strings"] = [_deal(i, name, 90000 - 7000 * i) for i, name in enumerate(unbroken)]
        ds["emoji_names"] = [
            _deal(0, "Zoë's 👩‍💻 Labs GmbH", 62000),
            _deal(1, "🇯🇵 Sakura Trading K.K.", 51000),
            _deal(2, "Café ☕ & Co", 43000),
            _deal(3, "🌍 Renewable Energy Holdings", 36000),
            _deal(4, "👨‍👩‍👧‍👦 Family Ventures", 28000),
            _deal(5, "🇨🇦 Montréal Innovation Inc.", 19000),
        ]
        ds["duplicates_ties"] = [
            _deal(0, "Twin Holdings", 50000),
            _deal(1, "Twin Holdings", 50000),
            _deal(2, "Equal Ventures", 50000),
            _deal(3, "Northstar Capital", 40000),
            _deal(4, "Blue Sky Partners", 40000),
            _deal(5, "Small Deal Co", 12000),
        ]
        seeded = random.Random(0)
        ds["huge_list"] = [
            _deal(i, every[i % len(every)], seeded.randint(1000, 2_000_000)) for i in range(5000)
        ]
        ds["messy_whitespace"] = [
            _deal(0, "  Acme   Holdings  ", 52000),
            _deal(1, "North\tStar Ventures", 41000),
            _deal(2, "Evergreen\nCapital", 30000),
        ]
    for k, v in ds.items():
        if k != "sample":  # only the sample arrives pre-sorted
            rng.shuffle(v)
    return {k: {"deals": v} for k, v in ds.items()}


def pipeline_expect(data, suite="v1"):
    deals = data["deals"]
    order_key = lambda d: (num(d["amount"]) is None, -(num(d["amount"]) or 0))
    order = sorted(deals, key=lambda d: order_key(d) + ((d["id"],) if suite == "v1" else ()))
    amounts = [num(d["amount"]) for d in deals if num(d["amount"]) is not None]
    items = {}
    for d in deals:
        a = num(d["amount"])
        items[d["id"]] = {"text": [d["company"]] + ([d["owner"]] if d["owner"] else []),
                          "amount": money(a) if a is not None else None}
    top = order[0] if order and num(order[0]["amount"]) is not None else None
    largest = ("text", top["company"]) if top else None
    if suite == "v2" and top:
        top_amount = num(top["amount"])
        largest = ("text_any", [d["company"] for d in deals if num(d["amount"]) == top_amount])
    result = {"items": items, "order": [d["id"] for d in order], "min_rows": min(len(deals), 20),
              "all_rows": len(deals) <= 60, "empty": not deals,
              "metrics": {"total_pipeline": ("amount", money(sum(amounts))), "deal_count": ("count", str(len(deals))),
                          **({"largest_deal": largest} if largest else {})}}
    if suite == "v2":
        result["tie_agnostic"] = True
        result["amounts"] = {d["id"]: num(d["amount"]) for d in deals}
    return result


VISUAL_CONTRACT = """Return one self-contained HTML file with inline CSS and JavaScript, no network
requests, external fonts, images or libraries. Render only from window.__DATA__, injected before your script.
Support 1280×800, 768×1024 and 375×812. Include a device-width viewport meta tag."""

CHART_BRIEF = """Tally & Rule needs a monthly bookings dashboard with a vertical linear bar chart.
window.__DATA__ = {"points": [{"id", "label", "amount"}]} in chronological order.
Amounts are integer dollars and may be positive, zero, negative or very large. Plot all points.
Use exactly one SVG rect or HTML bar with data-chart-mark="<id>" per point (zero may be 0–2px high).
Give the visible horizontal zero axis data-chart-zero. Positive bars rise from it and negatives fall
from it, all using the same linear pixels per dollar. Keep bar centers in chronological x order.
Give each readable x-axis label data-chart-tick="<id>", showing its full label directly below
its bar. Give each visible dollar label data-chart-value="<id>", showing full dollars such as
$1,234 or -$123, and label the zero axis $0 in an element with data-chart-origin.
Use readable text and keep labels within the screen without collisions."""

PRODUCT_BRIEF = """Tally & Rule needs a rotatable 3D product preview for a modular display quote.
window.__DATA__ = {"products": [{"id", "label", "width", "height", "depth", "color"}]}.
Use CSS 3D transforms with perspective to show every product as a box, using its relative dimensions
and color. Put data-scene on the visible viewport for the scene. Put data-object-id="<id>" on
each rendered object's visible anchor (e.g. front face) and data-object-label="<id>" on its
visible text label. Show each full label as text, spatially attached to its object, still legible
after rotation. Keep the whole scene and all objects in view. A horizontal pointer drag from
the scene center must rotate the objects visibly, including on narrow screens. Start in a 3D pose.
Use pointer events; render the new pose promptly and without network or console errors."""


def chart_datasets(suite="v1"):
    hard = [num(deal["amount"]) for deal in pipeline_datasets()["hard_numbers"]["deals"]]
    def points(labels, amounts):
        return {"points": [{"id": f"M{i}", "label": label, "amount": amount}
                           for i, (label, amount) in enumerate(zip(labels, amounts), 1)]}
    return {
        "sample": points(["Jan", "Feb", "Mar", "Apr"], [12000, 22000, 16000, 30000]),
        "long_names": points(["January forecast", "February actual", "March bookings"], [19000, 31000, 16000]),
        "hard_numbers": points(["Jan", "Feb", "Mar", "Apr"], [max(a for a in hard if a is not None), -420000000, 0, 999999999]),
        "other_scripts": points(["一月", "二月", "مارس", "أبريل"], [-42000, -12000, -33000, -25000]),
        "one_deal": points(["December"], [0]),
    }


def product_datasets(suite="v1"):
    def products(labels, sizes):
        return {"products": [dict(id=f"P{i}", label=label, width=w, height=h, depth=d, color=color)
                             for i, (label, (w, h, d), color) in enumerate(zip(
                                 labels, sizes, ("#1460ae", "#ae3b25", "#267154")), 1)]}
    return {
        "sample": products(["Counter", "Stand", "Display"], [(60, 44, 34), (36, 72, 34), (48, 54, 32)]),
        "long_names": products(["Extended counter", "Freestanding display"], [(60, 44, 34), (48, 54, 32)]),
        "hard_numbers": products(["Wide counter", "Tall panel", "Low shelf"], [(180, 44, 28), (36, 102, 34), (48, 22, 84)]),
        "other_scripts": products(["展示台", "מעמד", "カウンター"], [(60, 44, 34), (36, 72, 34), (48, 54, 32)]),
        "one_deal": products(["Solo tower"], [(32, 140, 50)]),
    }


SCREENS = {
    "pipeline": {"brief": PIPELINE_BRIEF, "datasets": pipeline_datasets, "expect": pipeline_expect},
    "bookings_chart": {"brief": CHART_BRIEF, "contract": VISUAL_CONTRACT, "datasets": chart_datasets},
    "product_3d": {"brief": PRODUCT_BRIEF, "contract": VISUAL_CONTRACT, "datasets": product_datasets},
}


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def has_amount(text, s):
    """True if the amount string is shown in full (not as part of a longer number)."""
    alts = [s] + ([s.replace("-", "\u2212", 1), "(" + s[1:] + ")"] if s.startswith("-") else [])
    return any(re.search(r"(?<![\d,.$\-\u2212])" + re.escape(a) + r"(?![\d]|,\d)", text) for a in alts)
