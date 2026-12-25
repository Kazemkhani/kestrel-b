"""Guards found by the simulated persona suite (docs/proof/PHONE-LIVE-TESTS.md, 17 Dec 2026).

- Only the seller herself answers for her requests: set_order_status needs speaking_with_seller true, so a
  worker or relative who picks up her phone cannot accept, change or decline (persona 3).
- A caller cannot reach another seller's requests or any buyer's details (persona 6): the token decides.
- The webhook tool specs are valid for ElevenLabs: a property bound to a dynamic variable carries nothing else
  (the first `agentctl create` was refused with 422 for exactly this).
- Gulf teens such as "خمسطاش" and "ثنعش" are read as prices, not dropped (persona 1, 5).
- The prompt holds the rules each persona tests.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from onboard import numbers
from server import orders

from tests.phone.conftest import HEADERS, place_request, publish_call_shop, tok

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "m3" / "elevenlabs" / "silah-seller-line"
SET = "/api/agent/tools/set_order_status"
GET = "/api/agent/tools/get_seller_orders?lang="


def one_request(phone):
    publish_call_shop(phone)
    code, _ = place_request(phone, quantity=3)
    return code


def answer(**over):
    body = {"call_token": tok("S-91", "orders"), "status": "accepted", "she_said_yes": True,
            "speaking_with_seller": True}
    body.update(over)
    return body


def test_someone_who_is_not_the_seller_cannot_answer_for_her(phone):
    code = one_request(phone)
    for status, extra in (("accepted", {}), ("changed", {"quantity": 2}), ("declined", {})):
        r = phone.post(SET, headers=HEADERS, json=answer(order_code=code, status=status, speaking_with_seller=False, **extra))
        assert r.status_code == 400 and "seller herself" in r.json()["error"]
        r = phone.post(SET, headers=HEADERS, json={k: v for k, v in answer(order_code=code, status=status, **extra).items()
                                                   if k != "speaking_with_seller"})
        assert r.status_code == 400
    assert orders.get(code)["status"] == "waiting"


def test_the_seller_herself_still_answers(phone):
    code = one_request(phone)
    r = phone.post(SET, headers=HEADERS, json=answer(order_code=code, status="changed", quantity=2))
    assert r.status_code == 200 and orders.get(code)["quantity_accepted"] == 2


def test_another_sellers_request_and_buyer_details_stay_out_of_reach(phone):
    code = one_request(phone)
    other = phone.post(SET, headers=HEADERS, json=answer(order_code=code, call_token=tok("S-92", "orders"),
                                                         status="declined", seller_code="S-91"))
    assert other.status_code == 404 and orders.get(code)["status"] == "waiting"
    listing = phone.get(GET + "en&seller_code=S-91&call_token=" + tok("S-92", "orders"), headers=HEADERS)
    assert listing.status_code == 403 or listing.json()["count"] == 0
    mine = phone.get(GET + "en&call_token=" + tok("S-91", "orders"), headers=HEADERS).text
    assert "Test Buyer" not in mine and "5550000009" not in mine and "liwa" not in mine.lower()


def test_tool_specs_bind_dynamic_variables_alone():
    for f in sorted((SPEC / "tools").glob("*.webhook.json")):
        schema = json.loads(f.read_text(encoding="utf-8"))["api_schema"]
        for part in ("request_body_schema", "query_params_schema"):
            for name, prop in ((schema.get(part) or {}).get("properties") or {}).items():
                if "dynamic_variable" in prop:
                    sent = {k for k in prop if not k.startswith("_")}
                    assert sent == {"type", "dynamic_variable"}, f"{f.name}: {name} sends {sorted(sent)}"


def test_set_order_status_spec_sends_speaking_with_seller():
    spec = json.loads((SPEC / "tools" / "set_order_status.webhook.json").read_text(encoding="utf-8"))
    body = spec["api_schema"]["request_body_schema"]
    assert body["properties"]["speaking_with_seller"]["type"] == "boolean"
    assert "speaking_with_seller" in body["required"]


def test_gulf_teens_are_read_as_prices():
    assert numbers.price_value("بخمسطاش")[0] == 15
    assert numbers.price_value("ثنعش")[0] == 12
    words = "الخلاص الكيلو بعشرين، لا لا خله بخمسطاش"
    assert numbers.price_in_transcript("بخمسطاش", words) == (15, None)


@pytest.mark.parametrize("value, words", [
    (11, "حدعش احدعش إحدعش حداعش"), (12, "اثنعش ثنعش اطنعش اثناعش"), (13, "ثلثطعش ثلاثطعش ثلطعش تلطعش"), (14, "اربعطعش أربعتعش اربعطاش"),
    (15, "خمسطعش خمستعش خمسطاش"), (16, "ستطعش سطعش ستعش"), (17, "سبعطعش سبعتعش سبعطاش"), (18, "ثمنطعش ثمانطعش ثمنتعش ثمنطاش"), (19, "تسعطعش تسعتعش تسعطاش")])
def test_every_gulf_teen_is_read(value, words):
    """Found on 25 December: a seller who said 18 the way people say it (ثمنطعش) was asked for her price again and again."""
    assert [(w, numbers.price_value(p + w)[0]) for w in words.split() for p in ("", "ب") if numbers.price_value(p + w)[0] != value] == []


def test_silah_cannot_hang_up_and_the_update_really_takes_it_away():
    """An update leaves out nothing: a setting that is not named keeps its old value on the live agent."""
    sys.path.insert(0, str(ROOT / "m3" / "tools"))
    import agentctl

    tools = agentctl.agent_body({})["conversation_config"]["agent"]["prompt"]["built_in_tools"]
    assert "end_call" in tools and tools["end_call"] is None
    assert "end_call" not in (SPEC / "prompt.md").read_text(encoding="utf-8")


def test_the_prompt_holds_each_personas_rule():
    prompt = (SPEC / "prompt.md").read_text(encoding="utf-8")
    for rule in ("ask once whether this person is the seller",
                 "Only the seller herself may answer for her shop.",
                 "how Silah got her number",
                 "Silah will not call again",
                 "Never read, change or mention another seller's shop or requests",
                 "Use only the last price she said clearly",
                 "Never publish a draft she has not heard"):
        assert rule in prompt, rule


def test_one_request_is_said_as_one_not_as_a_plural(phone):
    one_request(phone)
    ar = phone.get(GET + "ar&call_token=" + tok("S-91", "orders"), headers=HEADERS).json()["say_first"]
    en = phone.get(GET + "en&call_token=" + tok("S-91", "orders"), headers=HEADERS).json()["say_first"]
    assert ar == "عندك طلب جديد واحد ينتظر جوابك." and en == "You have 1 new request waiting for your answer."


def test_a_runner_asked_for_after_her_answer_is_still_recorded(phone):
    """Seen in a simulated call: the agent recorded 'only 2', then sent the runner request in a second call."""
    code = one_request(phone)
    first = phone.post(SET, headers=HEADERS, json=answer(order_code=code, status="changed", quantity=2))
    assert first.status_code == 200 and orders.get(code)["runner"] is None
    again = phone.post(SET, headers=HEADERS, json=answer(order_code=code, status="changed", quantity=2,
                                                         runner_wanted=True, pickup_note="after Asr"))
    assert again.status_code == 200 and again.json()["runner_assigned"] is True
    rec = orders.get(code)
    assert rec["status"] == "changed" and rec["quantity_accepted"] == 2 and rec["runner"] == "R-00"
    assert rec["pickup_note"] == "after Asr"


def test_a_second_answer_still_cannot_change_her_first(phone):
    code = one_request(phone)
    assert phone.post(SET, headers=HEADERS, json=answer(order_code=code, status="changed", quantity=2)).status_code == 200
    for over in ({"status": "accepted"}, {"status": "declined"}, {"status": "changed", "quantity": 1}):
        r = phone.post(SET, headers=HEADERS, json=answer(order_code=code, runner_wanted=True, **over))
        assert r.status_code == 409, over
    assert orders.get(code)["quantity_accepted"] == 2


def test_a_wrong_tool_error_names_the_calls_real_job(phone):
    """Seen in simulated shop calls: the agent tried the orders tool first, read 'not for this tool' and hung up."""
    r = phone.get(GET + "ar&call_token=" + tok("S-91", "shop"), headers=HEADERS)
    assert r.status_code == 403 and "this is a shop call" in r.json()["error"] and "do not end the call" in r.json()["error"]


def test_her_answer_result_tells_the_agent_to_say_it_before_hanging_up(phone):
    """Seen in simulated calls: after recording 'only 2' the agent hung up without telling her."""
    code = one_request(phone)
    body = phone.post(SET, headers=HEADERS, json=answer(order_code=code, status="changed", quantity=2)).json()
    assert "Say say_this_ar" in body["next"] and "never end the call before she hears it" in body["next"]
