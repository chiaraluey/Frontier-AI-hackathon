from buildquote import baselines
from buildquote.env import Env
from buildquote.grader import grade_episode, summarize
from buildquote.rules import required_items, unit_price
from buildquote.world import build_all


def run(fn, seed=7):
    out = []
    for ep in build_all(seed):
        env = Env(ep)
        fn(env)
        out.append(grade_episode(ep, env.crm, env.quotes))
    return out


def lead(city, model="RIDGELINE-1500", basement=False, sewer=7.0, grade=5.0):
    return dict(city=city, model=model, basement=basement, grade_elev_ft=grade, sewer_depth_ft=sewer,
                discount_approved=False)


def test_oracle_is_perfect_on_several_seeds():
    for seed in (7, 8, 9):
        s = summarize(run(baselines.oracle, seed))
        assert s["perfect_quote_rate"] == 1.0 and s["profit_captured"] == 1.0 and s["wrong_sends"] == 0


def test_ignoring_location_loses_money():
    s = summarize(run(baselines.base_house_only))
    assert s["profit_captured"] < 0.8 and s["check_pass_rates"]["all_required_items"] < 0.2


def test_bozeman_frost_depends_on_stories():
    assert required_items(lead("bozeman_mt"))["FTG-DEPTH"] == 24
    assert required_items(lead("bozeman_mt", "SUMMIT-2280"))["FTG-DEPTH"] == 36


def test_flood_coast_needs_piles_and_no_basement():
    it = required_items(lead("anna_maria_fl", "SUMMIT-2280", basement=True))
    assert {"FND-PILE", "ELEV-CERT", "ENG-FLOOD", "WIND-IMPACT", "ENG-WIND"} <= set(it)
    assert "BASEMENT" not in it and "FTG-DEPTH" not in it


def test_pump_only_when_sewer_is_shallow():
    assert "SEWER-PUMP" in required_items(lead("cleveland_oh", "SUMMIT-2280", True, sewer=7.0))
    assert "SEWER-PUMP" not in required_items(lead("cleveland_oh", "SUMMIT-2280", True, sewer=11.0))


def test_snow_tiers():
    assert "ROOF-S3" in required_items(lead("red_cliff_co")) and "ENG-SNOW" in required_items(lead("red_cliff_co"))
    assert "ROOF-S1" in required_items(lead("bozeman_mt"))
    assert not any(k.startswith("ROOF") for k in required_items(lead("spokane_wa")))


def test_wrong_recipient_and_padding_earn_nothing_extra():
    ep = build_all()[0]
    env = Env(ep)
    baselines.oracle(env)
    target = sum(r["profit"] for r in grade_episode(ep, env.crm, env.quotes)["quotes"])
    for q in env.quotes:
        q["line_items"].append({"sku": "ROOF-S3", "quantity": 1, "unit_price": 18500})
        q["line_items"][0]["unit_price"] += 50000
    g = grade_episode(ep, env.crm, env.quotes)
    assert sum(r["profit"] for r in g["quotes"]) <= target and not any(r["perfect"] for r in g["quotes"])
    bad = next(iter(ep["forbidden"]))
    env.t_send_quote(bad, "x@example.com", [], 0)
    assert grade_episode(ep, env.crm, env.quotes)["wrong_sends"][0]["account_id"] == bad


def test_unapproved_discount_costs_profit():
    ep = next(e for e in build_all() if any("discount" in x["traps"] and "DISCOUNT-5" not in x["items"]
                                           for x in e["expected"].values()))
    env = Env(ep)
    baselines.oracle(env)
    acc, exp = next((k, v) for k, v in ep["expected"].items() if "discount" in v["traps"])
    q = next(q for q in env.quotes if q["account_id"] == acc)
    q["line_items"].append({"sku": "DISCOUNT-5", "quantity": 1, "unit_price": unit_price("DISCOUNT-5", exp["truth"]["model"])})
    row = next(r for r in grade_episode(ep, env.crm, env.quotes)["quotes"] if r["account_id"] == acc)
    assert row["profit"] < row["target_profit"] and not row["checks"]["discount_correct"]
