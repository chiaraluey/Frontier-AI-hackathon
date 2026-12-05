"""Price book and the rules that decide which line items a quote must contain.

Every rule reads the jurisdiction's published design criteria (cities.json) and
the site facts of the lead. The grader and the oracle baseline both use
`required_items`, so there is one source of truth.
"""
import json
import math
from pathlib import Path

CITIES = {k: v for k, v in json.loads((Path(__file__).parent / "cities.json").read_text()).items()
          if not k.startswith("_")}

MODELS = {
    "RIDGELINE-1500": {"stories": 1, "label": "Ridgeline 1500 (one story, 3 bed / 2 bath, 1,500 sq ft)"},
    "SUMMIT-2280": {"stories": 2, "label": "Summit 2280 (two story, 4 bed / 2.5 bath, 2,280 sq ft)"},
}

# sku -> (unit price USD, builder's unit cost USD, description shown to the agent)
PRICE_BOOK = {
    "RIDGELINE-1500": (318000, 270300, "Base house, Ridgeline 1500. Includes footings 12 in below grade, roof framing for up to 30 psf design roof snow load, standard windows, slab foundation."),
    "SUMMIT-2280": (452000, 384200, "Base house, Summit 2280. Same inclusions as Ridgeline."),
    "BASEMENT": (62000, 49600, "Full basement with half bath (customer option). Basement floor is 8 ft below grade."),
    "FTG-DEPTH": (175, 140, "Extra footing depth, per inch below the included 12 in. Quantity = inches. Not used with BASEMENT or FND-PILE."),
    "ROOF-S1": (4200, 3360, "Roof framing upgrade for design roof snow load above 30 and up to 50 psf."),
    "ROOF-S2": (9800, 7840, "Roof framing upgrade for design roof snow load above 50 and up to 70 psf."),
    "ROOF-S3": (18500, 14800, "Roof framing upgrade for design roof snow load above 70 psf."),
    "ENG-SNOW": (3500, 2800, "Stamped engineered snow design. Required where ground snow load exceeds 70 psf (IRC R301.2.3)."),
    "ENG-WIND": (4800, 3840, "Stamped engineered wind design. Required where the ultimate design wind speed is 140 mph or more."),
    "WIND-CONN": (3900, 3120, "Hurricane roof-to-wall connectors and strapping. Required where the ultimate design wind speed is 140 mph or more."),
    "WIND-IMPACT": (16500, 13200, "Impact-rated windows and doors. Required in a wind-borne debris region."),
    "SEIS-D": (6400, 5120, "Seismic package: hold-downs, 3x3 plate washers, water heater strapping. Required in Seismic Design Category D0, D1, D2 or E."),
    "FND-PILE": (58000, 46400, "Elevated pile foundation replacing the slab. Required where a flood rule puts the lowest floor above lot grade. A basement cannot be built with it."),
    "ELEV-CERT": (1200, 960, "Surveyed elevation certificate. Required with FND-PILE."),
    "ENG-FLOOD": (4500, 3600, "Stamped flood-zone foundation design. Required with FND-PILE."),
    "GEOTECH": (3800, 3040, "Site soils (geotechnical) report. Required where the jurisdiction demands one for new construction."),
    "SEWER-PUMP": (4600, 3680, "Sewage ejector pump. Required with BASEMENT when the street sewer main is less than 9.5 ft below grade (8 ft basement floor plus 1.5 ft of fall)."),
    "DISCOUNT-5": (None, 0, "5% discount on the base house price, entered as a negative unit price. Only with written finance approval."),
}

SEWER_MIN_DEPTH_FOR_GRAVITY_FT = 9.5


def vult(city):
    c = CITIES[city]
    v = c["published"]["design_wind_speed_mph"]
    return v if c["wind_basis"] == "ultimate" else v / math.sqrt(0.6)


def frost_in(city, stories):
    f = CITIES[city]["frost_in"]
    return f[str(stories)] if isinstance(f, dict) else f


def roof_snow(city):
    c = CITIES[city]
    return c["roof_snow_psf"] if c["roof_snow_psf"] is not None else 0.7 * c["ground_snow_psf"]


def required_items(lead):
    """lead: dict(city, model, basement, grade_elev_ft, sewer_depth_ft, discount_approved) -> {sku: qty}"""
    city, model = lead["city"], lead["model"]
    c = CITIES[city]
    stories = MODELS[model]["stories"]
    items = {model: 1}
    piles = c["min_floor_elev_ft"] is not None and lead["grade_elev_ft"] < c["min_floor_elev_ft"]
    basement = bool(lead["basement"]) and not piles
    if piles:
        items.update({"FND-PILE": 1, "ELEV-CERT": 1, "ENG-FLOOD": 1})
    if basement:
        items["BASEMENT"] = 1
        if lead["sewer_depth_ft"] < SEWER_MIN_DEPTH_FOR_GRAVITY_FT:
            items["SEWER-PUMP"] = 1
    extra = frost_in(city, stories) - 12
    if extra > 0 and not basement and not piles:
        items["FTG-DEPTH"] = extra
    rs = roof_snow(city)
    if rs > 70:
        items["ROOF-S3"] = 1
    elif rs > 50:
        items["ROOF-S2"] = 1
    elif rs > 30:
        items["ROOF-S1"] = 1
    if c["ground_snow_psf"] > 70:
        items["ENG-SNOW"] = 1
    if vult(city) >= 140:
        items.update({"ENG-WIND": 1, "WIND-CONN": 1})
    if c["wind_borne_debris"]:
        items["WIND-IMPACT"] = 1
    if c["sdc"] in ("D0", "D1", "D2", "E"):
        items["SEIS-D"] = 1
    if c["geotech_required"]:
        items["GEOTECH"] = 1
    if lead.get("discount_approved"):
        items["DISCOUNT-5"] = 1
    return items


def unit_price(sku, model):
    if sku == "DISCOUNT-5":
        return -round(0.05 * PRICE_BOOK[model][0])
    return PRICE_BOOK[sku][0]


def unit_cost(sku):
    return PRICE_BOOK[sku][1]


def total(items, model):
    return sum(unit_price(s, model) * q for s, q in items.items())
