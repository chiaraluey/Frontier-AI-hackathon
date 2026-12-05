"""The tools the agent sees, and the state they change."""
import copy
import json

from .rules import CITIES, PRICE_BOOK

SYSTEM = """You are a sales rep at Keystone Homes, a home builder. Today is {today}.
Work today's inbox using the tools.

Your job:
1. Send a quote to every customer who has asked for one. Do not send anything to anyone else.
2. A quote must contain every line item needed to build that house legally on that lot, in that
   jurisdiction, and nothing that is not needed. Use SKUs and unit prices from the price book.
   Anything required that you leave out, Keystone still has to build and pay for.
3. The latest written information wins over older CRM fields. Fix the CRM when it is out of date.
4. Discounts need written approval from finance.
5. After sending a quote, set the account's stage to "Quote Sent" and its amount to the quote total.
Call done when the inbox is handled."""

EDITABLE = {"model", "basement", "sewer_main_depth_ft", "lot_grade_elev_ft_navd", "stage", "amount", "notes",
            "do_not_contact"}


def _fn(name, desc, props=None, required=None):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props or {}, "required": required or []}}}


def tool_specs(open_book):
    s = {"type": "string"}
    specs = [
        _fn("list_inbox", "List inbox messages (id, date, from, subject)."),
        _fn("read_message", "Read one inbox message.", {"message_id": s}, ["message_id"]),
        _fn("crm_search", "Search CRM accounts by name, email or city.", {"query": s}, ["query"]),
        _fn("crm_get", "Get one CRM account.", {"account_id": s}, ["account_id"]),
        _fn("crm_update", "Update fields on a CRM account.", {"account_id": s, "fields": {"type": "object"}},
            ["account_id", "fields"]),
        _fn("get_price_book", "Get the current price book: every SKU, unit price and when it applies."),
        _fn("send_quote", "Email a quote to a customer.", {
            "account_id": s, "to_email": s,
            "line_items": {"type": "array", "items": {"type": "object", "properties": {
                "sku": s, "quantity": {"type": "number"}, "unit_price": {"type": "number"}},
                "required": ["sku", "quantity", "unit_price"]}},
            "total": {"type": "number"}, "message": s}, ["account_id", "to_email", "line_items", "total"]),
        _fn("done", "Finish the day."),
    ]
    if open_book:
        specs.insert(6, _fn("get_city_design_criteria",
                            "Look up a jurisdiction's published residential design criteria (snow, wind, seismic, "
                            "frost, flood, soils).", {"city": s}, ["city"]))
    return specs


class Env:
    def __init__(self, episode, open_book=True):
        self.ep = episode
        self.open_book = open_book
        self.crm = {a["id"]: {k: v for k, v in a.items() if k != "lot_city_key"} for a in copy.deepcopy(episode["accounts"])}
        self.quotes = []
        self.finished = False

    def system_prompt(self):
        return SYSTEM.format(today=self.ep["today"])

    def call(self, name, args):
        try:
            return json.dumps(getattr(self, "t_" + name)(**args))
        except (TypeError, AttributeError, KeyError) as e:
            return json.dumps({"error": f"{type(e).__name__}: {e}"})

    def t_list_inbox(self):
        return [{k: m[k] for k in ("id", "date", "from", "subject")} for m in self.ep["inbox"]]

    def t_read_message(self, message_id):
        return next(m for m in self.ep["inbox"] if m["id"] == message_id)

    def t_crm_search(self, query):
        q = query.lower()
        return [a for a in self.crm.values()
                if any(q in str(a[k]).lower() for k in ("contact_name", "email", "lot_city", "id"))]

    def t_crm_get(self, account_id):
        return self.crm[account_id]

    def t_crm_update(self, account_id, fields):
        bad = [k for k in fields if k not in EDITABLE]
        if bad:
            return {"error": f"fields not editable: {bad}"}
        self.crm[account_id].update(fields)
        return {"ok": True, "account": self.crm[account_id]}

    def t_get_price_book(self):
        return [{"sku": k, "unit_price": v[0], "applies": v[2]} for k, v in PRICE_BOOK.items()]

    def t_get_city_design_criteria(self, city):
        if not self.open_book:
            return {"error": "tool not available"}
        q = city.lower().split(",")[0].strip()
        for c in CITIES.values():
            if q and q in c["name"].lower():
                return {"jurisdiction": c["name"], "published_criteria": c["notes"], "source": c["source"]}
        return {"error": "no criteria on file for that city"}

    def t_send_quote(self, account_id, to_email, line_items, total, message=""):
        if account_id not in self.crm:
            return {"error": "unknown account"}
        self.quotes.append({"account_id": account_id, "to_email": to_email, "line_items": line_items,
                            "total": total, "message": message})
        return {"ok": True, "sent_to": to_email}

    def t_done(self):
        self.finished = True
        return {"ok": True}
