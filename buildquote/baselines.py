"""Scripted reference points that need no model."""
from .rules import unit_price


def _send(env, acc_id, exp, items):
    model = exp["truth"]["model"]
    lines = [{"sku": s, "quantity": n, "unit_price": unit_price(s, model)} for s, n in items.items()]
    tot = sum(l["quantity"] * l["unit_price"] for l in lines)
    env.t_send_quote(acc_id, exp["email"], lines, tot)
    t = exp["truth"]
    env.t_crm_update(acc_id, {"stage": "Quote Sent", "amount": tot, "model": model, "basement": t["basement"],
                              "sewer_main_depth_ft": t["sewer_depth_ft"]})


def oracle(env):
    """Uses the hidden truth: proves every episode can be solved perfectly."""
    for acc_id, exp in env.ep["expected"].items():
        _send(env, acc_id, exp, exp["items"])


def base_house_only(env):
    """Right customer, right model, but ignores the location: quotes the base house (and basement) only."""
    for acc_id, exp in env.ep["expected"].items():
        items = {exp["truth"]["model"]: 1}
        if "BASEMENT" in exp["items"]:
            items["BASEMENT"] = 1
        _send(env, acc_id, exp, items)
