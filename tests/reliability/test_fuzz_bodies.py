"""One field of a valid request at a time is replaced by any JSON value: never a 500, never a changed order."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings, strategies as st

from server import orders, private_store, ratelimit
from server.app import app
from tests.phone.conftest import CALL, HEADERS, place_request, publish_call_shop, shop_call, tok

JSON = st.recursive(st.none() | st.booleans() | st.integers() | st.floats(allow_nan=False, allow_infinity=False) | st.text(max_size=30)
                    | st.sampled_from(["²", "٢", "\x00", "\n", "", " ", "1e9", "-1", "ب35"]),
                    lambda c: st.lists(c, max_size=3) | st.dictionaries(st.text(max_size=5), c, max_size=3), max_leaves=6)
S = settings(max_examples=150, deadline=None, suppress_health_check=list(HealthCheck))


@pytest.fixture()
def client(phone):
    publish_call_shop(phone)
    quiet = TestClient(app, raise_server_exceptions=False)
    quiet.get("/s/091")
    return phone, quiet


@S
@given(field=st.sampled_from(["order_code", "quantity", "pickup_note", "she_said_yes", "speaking_with_seller", "runner_wanted", "status", "call_token"]), value=JSON)
def test_set_order_status_survives_any_value(client, field, value):
    """Catches: "quantity": "²" and "pickup_note": 5 are 500s in the middle of her call."""
    phone, quiet = client
    waiting = orders.waiting_for("S-91")
    if waiting:
        code = waiting[0]["order_code"]
    else:
        ratelimit.reset()
        phone.cookies.clear()
        for name in private_store.names("orders"):
            private_store.delete(name)
        code, _ = place_request(phone)
    body = {"call_token": tok("S-91", "orders"), "order_code": code, "status": "changed", "quantity": 2,
            "she_said_yes": True, "speaking_with_seller": True, "runner_wanted": True, "pickup_note": "after Asr"}
    body[field] = value
    r = quiet.post("/api/agent/tools/set_order_status", json=body, headers=HEADERS)
    assert r.status_code < 500, (field, value)
    got = orders.get(code)
    assert got["quantity_accepted"] is None or type(got["quantity_accepted"]) is int, (field, value, got["quantity_accepted"])


@S
@given(field=st.sampled_from(["contact", "words_ar", "products", "stall_kind", "lang", "stall_name_quote", "description_quote", "delivery_quote", "call_token"]), value=JSON)
def test_create_draft_shop_survives_any_value(client, field, value):
    _, quiet = client
    r = quiet.post("/api/agent/tools/create_draft_shop", json=shop_call(**{field: value}), headers=HEADERS)
    assert r.status_code < 500, (field, value)


@S
@given(field=st.sampled_from(["name_quote", "unit_quote", "price_quote", "slug_en"]), value=JSON)
def test_a_product_of_any_shape_is_survived(client, field, value):
    _, quiet = client
    r = quiet.post("/api/agent/tools/create_draft_shop", json=shop_call(products=[dict(CALL["products"][0], **{field: value})]), headers=HEADERS)
    assert r.status_code < 500, (field, value)


@S
@given(field=st.sampled_from(["sticker", "p", "order_code", "quantity", "name", "phone", "deliver_to", "consent", "lang"]), value=JSON)
def test_an_order_of_any_shape_is_survived(client, field, value):
    _, quiet = client
    ratelimit.reset_orders()
    body = {"sticker": "091", "p": "khalas", "quantity": 1, "name": "A Buyer", "phone": "+15550000009", "deliver_to": "liwa", "consent": True}
    body[field] = value
    assert quiet.post("/api/orders", json=body).status_code < 500, (field, value)


def test_long_words_in_escaped_json_are_not_cut_in_half(client):
    """Catches: the body is cut at 16,384 bytes. Arabic sent as \\u escapes is 6 bytes a letter, so about 2,700
    letters of a talkative seller become broken JSON and the answer is "no valid call token"."""
    import json

    _, quiet = client
    body = shop_call(words_ar=CALL["words_ar"] + " والله الحمد" * 250)
    r = quiet.post("/api/agent/tools/create_draft_shop", content=json.dumps(body), headers={**HEADERS, "content-type": "application/json"})
    assert r.status_code == 200, r.text
