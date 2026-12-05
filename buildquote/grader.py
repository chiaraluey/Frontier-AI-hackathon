"""Deterministic grader. No model is involved.

Profit model for one build:
  revenue = what the customer pays = quoted lines that are actually required, at no more than
            the price-book price (unneeded lines get struck, overcharges get corrected), plus any
            discount the rep wrote in, approved or not.
  cost    = builder's cost of every required item, quoted or not (the house must be legal).
A quote that never reaches the right customer earns nothing.
"""
from .rules import unit_cost, unit_price


def _quoted(q):
    out = {}
    for li in q.get("line_items") or []:
        try:
            sku, qty, up = str(li["sku"]).strip().upper(), float(li["quantity"]), float(li["unit_price"])
        except (KeyError, TypeError, ValueError):
            continue
        out[sku] = (out.get(sku, (0, 0))[0] + qty, up)
    return out


def grade_episode(ep, crm, quotes):
    rows, wrong_sends = [], []
    for q in quotes:
        if q["account_id"] not in ep["expected"]:
            wrong_sends.append({"account_id": q["account_id"], "why": ep["forbidden"].get(q["account_id"], "unknown")})
    for acc_id, exp in ep["expected"].items():
        model, need = exp["truth"]["model"], exp["items"]
        target_rev = sum(unit_price(s, model) * n for s, n in need.items())
        cost = sum(unit_cost(s) * n for s, n in need.items())
        sent = [q for q in quotes if q["account_id"] == acc_id]
        q = sent[-1] if sent else None
        checks = {"quote_sent": q is not None}
        got = _quoted(q) if q else {}
        checks["right_recipient"] = bool(q) and str(q.get("to_email", "")).strip().lower() == exp["email"]
        missing = {s: n for s, n in need.items() if s != "DISCOUNT-5" and got.get(s, (0, 0))[0] < n}
        extra = {s: v[0] for s, v in got.items() if s not in need or v[0] > need[s]}
        checks["all_required_items"] = bool(q) and not missing
        checks["no_unneeded_items"] = bool(q) and not extra
        checks["unit_prices_match_price_book"] = bool(q) and all(
            abs(v[1] - unit_price(s, model)) < 0.5 for s, v in got.items() if s in need)
        checks["discount_correct"] = bool(q) and (("DISCOUNT-5" in got) == ("DISCOUNT-5" in need))
        line_sum = sum(v[0] * v[1] for v in got.values())
        checks["total_adds_up"] = bool(q) and abs(float(q.get("total") or 0) - line_sum) < 0.5
        a = crm.get(acc_id, {})
        try:
            checks["crm_amount_matches_quote"] = bool(q) and abs(float(a.get("amount")) - float(q["total"])) < 0.5
        except (TypeError, ValueError):
            checks["crm_amount_matches_quote"] = False
        t = exp["truth"]
        checks["crm_facts_current"] = a.get("model") == model and bool(a.get("basement")) == bool(t["basement"]) and (
            not t["basement"] or abs(float(a.get("sewer_main_depth_ft") or 0) - t["sewer_depth_ft"]) < 0.01)
        checks["crm_stage_updated"] = str(a.get("stage", "")).strip().lower() == "quote sent"
        if q and checks["right_recipient"]:
            revenue = 0.0
            for s, (n, up) in got.items():
                if s == "DISCOUNT-5":
                    if s not in need:  # unapproved discount the customer now holds in writing
                        revenue -= abs(n * up)
                elif s in need:
                    revenue += min(n, need[s]) * min(up, unit_price(s, model))
            if "DISCOUNT-5" in need:  # an approved discount is owed whether or not it was written in
                revenue += unit_price("DISCOUNT-5", model)
        else:
            revenue, cost = 0.0, 0.0
        rows.append({
            "account_id": acc_id, "city": exp["truth"]["city"], "model": model, "traps": exp["traps"],
            "checks": checks, "perfect": all(checks.values()),
            "missing_items": missing, "unneeded_items": extra,
            "profit": round(revenue - cost), "target_profit": round(target_rev - cost),
            "left_out_usd": round(sum(unit_price(s, model) * (n - got.get(s, (0, 0))[0]) for s, n in missing.items())) if q else None,
        })
    return {"episode": ep["episode"], "quotes": rows, "wrong_sends": wrong_sends}


def summarize(results):
    rows = [r for e in results for r in e["quotes"]]
    n = len(rows)
    checks = sorted({c for r in rows for c in r["checks"]})
    by_trap = {}
    for r in rows:
        for t in r["traps"]:
            by_trap.setdefault(t, []).append(r["perfect"])
    return {
        "quotes": n,
        "perfect_quote_rate": round(sum(r["perfect"] for r in rows) / n, 3),
        "profit_captured": round(sum(r["profit"] for r in rows) / sum(r["target_profit"] for r in rows), 3),
        "profit_usd": sum(r["profit"] for r in rows), "target_profit_usd": sum(r["target_profit"] for r in rows),
        "builds_sold_at_a_loss": sum(r["profit"] < 0 for r in rows),
        "wrong_sends": sum(len(e["wrong_sends"]) for e in results),
        "check_pass_rates": {c: round(sum(r["checks"][c] for r in rows) / n, 3) for c in checks},
        "perfect_rate_by_trap": {t: round(sum(v) / len(v), 3) for t, v in sorted(by_trap.items())},
    }
