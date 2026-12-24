"""What the voice service sends as `conversation`: the words of a simulated call, for tests."""

from __future__ import annotations

import json

from server import orders

SET = "/api/agent/tools/set_order_status"


def talk(*turns: tuple[str, str], results: list[dict] = ()) -> str:
    """turns: ("agent" or "user", words). results: earlier answers of set_order_status, put before the last agent turn."""
    rows = [{"role": who, "message": words} for who, words in turns]
    for r in results:
        rows.insert(max(0, len(rows) - 2), {"role": "tool", "tool_results": [{"tool_name": "set_order_status", "result_value": json.dumps(r, ensure_ascii=False)}]})
    return json.dumps({"x-elevenlabs-history": True, "entries": rows}, ensure_ascii=False)


def read_back(o: dict, amount: int) -> str:
    price = o.get("price_value")
    return f"للتأكيد: {amount} من {(o.get('product_names') or {}).get('ar') or o['product_id']}" + (f"، السعر {price:g} درهم للواحد" if price is not None else "") + ". صح؟"


def fits(body: dict) -> str:
    """The call that belongs to this answer: the read-back and a clear yes, or the request and a clear no."""
    o = orders.get(str(body.get("order_code") or "")) if orders.ORDER_CODE.match(str(body.get("order_code") or "")) else None
    if not o:
        return talk(("agent", "السلام عليكم"), ("user", "نعم"))
    if body.get("status") == "declined":
        return talk(("agent", read_back(o, o["quantity"])), ("user", "لا، ما أقدر عليه."))
    return talk(("agent", read_back(o, body.get("quantity") or o["quantity"])), ("user", "إي، صح."))


def agreed_to(first: dict) -> str:
    """Her yes to the read-back the server just asked for (the second half of every saved answer)."""
    return talk(("agent", first["say_this_ar"]), ("user", "إي، صح."))
