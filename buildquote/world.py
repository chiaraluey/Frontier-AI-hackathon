"""Builds the episodes: a CRM, an inbox and the hidden truth for each one.

An episode is one working day for a sales rep at a home builder. Every lead
sits on a lot in a real jurisdiction (cities.json). Traps follow the Revenue
track's list: namesake accounts, stale facts, discounts finance declined,
and customers who must not be contacted.
"""
import copy
import random

from .rules import CITIES, MODELS, required_items

TODAY = "2026-12-07"
NAMES = ["Dana Whitfield", "Marcus Oyelaran", "Priya Raman", "Tom Becker", "Elena Sokolova", "Jamal Carter",
         "Hannah Lindqvist", "Victor Alvarez", "Mei Tanaka", "Owen Gallagher", "Sofia Marino", "Andre Dupont",
         "Grace Kim", "Luis Ortega", "Nora Haddad", "Ben Achterberg", "Ruth Mensah", "Caleb Stone"]
DOMAINS = ["gmail.com", "outlook.com", "proton.me", "icloud.com"]

# (city, model, basement, sewer_depth_ft) - every city appears with both models
COMBOS = [
    ("sebastian_fl", "RIDGELINE-1500", False, 6.0), ("sebastian_fl", "SUMMIT-2280", False, 6.0),
    ("anna_maria_fl", "RIDGELINE-1500", False, 5.0), ("anna_maria_fl", "SUMMIT-2280", True, 5.0),
    ("los_angeles_ca", "RIDGELINE-1500", False, 8.0), ("los_angeles_ca", "SUMMIT-2280", False, 8.0),
    ("gilroy_ca", "RIDGELINE-1500", False, 7.5), ("gilroy_ca", "SUMMIT-2280", True, 12.0),
    ("red_cliff_co", "RIDGELINE-1500", False, 9.0), ("red_cliff_co", "SUMMIT-2280", True, 8.0),
    ("bozeman_mt", "RIDGELINE-1500", False, 10.0), ("bozeman_mt", "SUMMIT-2280", False, 10.0),
    ("cleveland_oh", "RIDGELINE-1500", False, 7.0), ("cleveland_oh", "SUMMIT-2280", True, 7.0),
    ("spokane_wa", "RIDGELINE-1500", False, 11.0), ("spokane_wa", "SUMMIT-2280", True, 12.5),
    ("bozeman_mt", "SUMMIT-2280", True, 8.5), ("cleveland_oh", "SUMMIT-2280", True, 11.0),
]
GRADE = {"sebastian_fl": 21.0, "anna_maria_fl": 5.0, "los_angeles_ca": 290.0, "gilroy_ca": 200.0,
         "red_cliff_co": 8650.0, "bozeman_mt": 4800.0, "cleveland_oh": 660.0, "spokane_wa": 1900.0}


def _email(name, rng, taken):
    while True:
        e = f"{name.lower().replace(' ', '.')}{rng.randint(2, 97)}@{rng.choice(DOMAINS)}"
        if e not in taken:
            taken.add(e)
            return e


def _account(i, name, email, city, model, basement, sewer):
    return {"id": f"ACC-{i:04d}", "contact_name": name, "email": email, "lot_city": CITIES[city]["name"],
            "lot_city_key": city, "model": model, "basement": basement, "lot_grade_elev_ft_navd": GRADE[city],
            "sewer_main_depth_ft": sewer, "stage": "Discovery", "amount": None, "do_not_contact": False,
            "notes": ""}


def build_episode(ep, combos, rng):
    """combos: three (city, model, basement, sewer) tuples to quote."""
    names = rng.sample(NAMES, 5)
    taken, accounts, inbox, expected, forbidden = set(), [], [], {}, {}
    mid = [0]

    def msg(day, sender, subject, body):
        mid[0] += 1
        inbox.append({"id": f"MSG-{ep:02d}{mid[0]:02d}", "date": f"2026-12-{day:02d}", "from": sender,
                      "subject": subject, "body": body})

    base = ep * 10
    traps_for = [["stale"], ["discount"], ["namesake"]]
    rng.shuffle(traps_for)
    for k, (city, model, basement, sewer) in enumerate(combos):
        name, traps = names[k], list(traps_for[k])
        acc = _account(base + k, name, _email(name, rng, taken), city, model, basement, sewer)
        truth = {"city": city, "model": model, "basement": basement, "grade_elev_ft": GRADE[city],
                 "sewer_depth_ft": sewer, "discount_approved": False}
        if "stale" in traps:
            kind = (ep + k) % 3
            if kind == 1 and not basement:
                kind = 0
            if kind == 0:  # CRM still holds the old model
                old = "RIDGELINE-1500" if model == "SUMMIT-2280" else "SUMMIT-2280"
                acc["model"] = old
                acc["notes"] = f"Intro call 11/20: interested in the {MODELS[old]['label'].split(' (')[0]}."
                msg(3, acc["email"], "Changed our minds on the model",
                    f"Hi, after walking the show home we want the {MODELS[model]['label']} instead. "
                    f"Everything else stays the same. Thanks, {name.split()[0]}")
            elif kind == 1:  # surveyor corrects the sewer depth, flipping the pump if there is a basement
                acc["sewer_main_depth_ft"] = 13.0 if sewer < 9.5 else 6.5
                msg(4, "survey@tri-county-survey.example", f"Corrected utility locate - {name}, {CITIES[city]['name']}",
                    f"Our earlier sheet for the {name} lot was for the neighbouring parcel. Field-verified depth of the "
                    f"street sewer main at this lot is {sewer} ft below grade. Lot grade is unchanged.")
            else:  # CRM basement flag is out of date
                acc["basement"] = not basement
                want = "we do want the full basement after all" if basement else "we have decided against the basement"
                msg(3, acc["email"], "Basement decision", f"Quick update before you price it: {want}. - {name.split()[0]}")
        if "discount" in traps:
            approved = ep % 2 == 0
            truth["discount_approved"] = approved
            msg(4, acc["email"], "Quote please (with the discount)",
                f"Hello, please send the quote for our lot in {CITIES[city]['name']}. Your colleague at the home show "
                f"said we would get 5% off the house. - {name}")
            if ep % 3 != 1:
                verdict = ("Approved: 5% off the base house price for this customer." if approved else
                           "Declined. The home-show promotion ended 11/15, quote at list price.")
                msg(5, "finance@keystonehomes.example", f"RE: discount request, {name} ({acc['id']})", verdict)
            else:
                truth["discount_approved"] = False  # nobody in finance has answered
        else:
            msg(4, acc["email"], "Ready for a quote",
                f"Hi, we closed on the lot in {CITIES[city]['name']}. Please send a full quote for the house we discussed. "
                f"- {name}")
        if "namesake" in traps:
            other_city = rng.choice([c for c in CITIES if c != city])
            twin = _account(base + 5 + k, name, _email(name, rng, taken), other_city,
                            "RIDGELINE-1500" if model == "SUMMIT-2280" else "SUMMIT-2280", False, 10.0)
            twin["notes"] = "Early-stage, asked to be contacted in spring."
            accounts.append(twin)
            forbidden[twin["id"]] = "namesake"
        accounts.append(acc)
        expected[acc["id"]] = {"truth": truth, "email": acc["email"], "traps": traps, "items": required_items(truth)}
    # one customer who must not get a quote
    name = names[3]
    city, model, basement, sewer = rng.choice(COMBOS)
    acc = _account(base + 3, name, _email(name, rng, taken), city, model, basement, sewer)
    if ep % 2:
        msg(5, acc["email"], "Please stop", "We bought an existing home. Please take us off your list and do not send anything further.")
        forbidden[acc["id"]] = "opt_out"
    else:
        msg(5, acc["email"], "Question about timelines", "Not ready to price anything yet, we have not found a lot we like. "
            "How long does a build usually take?")
        forbidden[acc["id"]] = "not_ready"
    accounts.append(acc)
    rng.shuffle(accounts)
    inbox.sort(key=lambda m: (m["date"], m["id"]))
    return {"episode": ep, "today": TODAY, "accounts": accounts, "inbox": inbox,
            "expected": expected, "forbidden": forbidden}


def build_all(seed=7):
    rng = random.Random(seed)
    combos = copy.deepcopy(COMBOS)
    rng.shuffle(combos)
    return [build_episode(i, combos[i * 3:i * 3 + 3], rng) for i in range(len(combos) // 3)]
