"""What the voice service sends as `conversation`: the words of a simulated call, for tests."""

from __future__ import annotations

import json

from server import orders

SET = "/api/agent/tools/set_order_status"


def talk(*turns: tuple[str, object]) -> str:
    """turns: ("agent", words), ("user", words) or ("tool", an answer of set_order_status), in order."""
    rows = [{"role": who, "message": x} if who != "tool" else
            {"role": who, "tool_results": [{"tool_name": "set_order_status", "result_value": json.dumps(x, ensure_ascii=False)}]} for who, x in turns]
    return json.dumps({"x-elevenlabs-history": True, "entries": rows}, ensure_ascii=False)


def read_back(o: dict, amount: int, refuse: bool = False) -> str:
    price = o.get("price_value")
    return ("للتأكيد، نرفض هذا الطلب: " if refuse else "للتأكيد: ") + f"{amount} من {(o.get('product_names') or {}).get('ar') or o['product_id']}" + (f"، السعر {price:g} درهم للواحد" if price is not None else "") + ". صح؟"


def fits(body: dict) -> str:
    """The call that belongs to this answer: the server's read-back of it, and a clear yes."""
    code, status = str(body.get("order_code") or ""), body.get("status")
    o = orders.get(code) if orders.ORDER_CODE.match(code) else None
    if not o:
        return talk(("agent", "السلام عليكم"), ("user", "نعم"))
    amount = int(body["quantity"]) if status == "changed" else o["quantity"]
    return talk(("tool", {"saved": False, "order_code": code, "answer": status, "quantity": amount}), ("agent", read_back(o, amount, status == "declined")), ("user", "إي، صح."))


def agreed_to(first: dict) -> str:
    """Her yes to the read-back the server just asked for (the second half of every saved answer)."""
    return talk(("tool", first), ("agent", first["say_this_ar"]), ("user", "إي، صح."))
