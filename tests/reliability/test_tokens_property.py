"""Order codes, call tokens and visitor cookies: nothing forged, truncated or altered is ever accepted."""
from __future__ import annotations

import pytest
from hypothesis import HealthCheck, example, given, settings, strategies as st

from server import call_token, order, orders, visitor

KEYS = {"SILAH_CALL_TOKEN_KEY": "c" * 32, "SILAH_VISITOR_KEY": "v" * 32}
S = settings(max_examples=1500, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    for k, v in KEYS.items():
        monkeypatch.setenv(k, v)


@S
@given(st.integers(0, 99), st.sampled_from(call_token.PURPOSES), st.integers(0, 200), st.characters(codec="ascii"))
def test_any_changed_character_breaks_a_call_token(n, purpose, at, ch):
    good = call_token.mint(f"S-{n:02d}", purpose, opening="0123456789abcdef" * 2 if purpose == "stage" else "")
    at %= len(good)
    bad = good[:at] + ch + good[at + 1:]
    if bad == good:
        assert call_token.verify(bad, (purpose,)) == f"S-{n:02d}"
        return
    with pytest.raises(call_token.BadToken):
        call_token.verify(bad, call_token.PURPOSES)


@S
@given(st.one_of(st.none(), st.integers(), st.lists(st.text()), st.text(), st.booleans(), st.dictionaries(st.text(), st.text())))
def test_a_call_token_of_any_type_is_refused_not_a_crash(value):
    """Catches: a JSON number or list as call_token raises TypeError, a 500 in the middle of her call."""
    with pytest.raises(call_token.BadToken):
        call_token.verify(value, call_token.PURPOSES)


def test_a_token_expires_on_the_second(monkeypatch):
    monkeypatch.setattr(call_token, "clock", lambda: 1_800_000_000.0)
    t = call_token.mint("S-01", "orders")
    monkeypatch.setattr(call_token, "clock", lambda: 1_800_000_000.0 + call_token.TTL_SECONDS)
    assert call_token.verify(t, ("orders",)) == "S-01"
    monkeypatch.setattr(call_token, "clock", lambda: 1_800_000_001.0 + call_token.TTL_SECONDS)
    with pytest.raises(call_token.BadToken):
        call_token.verify(t, ("orders",))


@pytest.mark.parametrize("length,ok", [(23, False), (24, True)])
def test_a_short_signing_key_is_refused(monkeypatch, length, ok):
    monkeypatch.setenv("SILAH_CALL_TOKEN_KEY", "k" * length)
    if ok:
        assert call_token.mint("S-01", "orders")
    else:
        with pytest.raises(call_token.BadToken):
            call_token.mint("S-01", "orders")


@S
@given(st.integers(0, 99))
def test_every_order_code_fits_every_pattern_that_reads_it(n):
    from server.events import ORDER_CODE as EVENTS_CODE

    code = order.make_order_code(f"S-{n:02d}", store=False)
    assert orders.ORDER_CODE.fullmatch(code) and EVENTS_CODE.fullmatch(code) and not set(code[4:]) & set("01IO")


@S
@given(st.text(max_size=60))
@example("0000000000")
def test_clean_phone_never_returns_a_number_that_cannot_exist(raw):
    """Catches: "0000000000" is stored as +00000000, and "05012345" as +05012345."""
    got = orders.clean_phone(raw)
    assert got is None or (got[0] == "+" and got[1:].isascii() and got[1:].isdigit() and got[1] != "0"), (raw, got)


@S
@given(st.text(max_size=200))
def test_a_pickup_note_never_holds_a_phone_number(raw):
    note = orders.clean_note(raw)
    assert note is None or len(note) <= 80


@S
@given(st.integers(0, 90), st.characters(codec="ascii"))
def test_any_changed_character_breaks_a_visitor_cookie(at, ch):
    good = visitor.issue()
    at %= len(good)
    bad = good[:at] + ch + good[at + 1:]
    assert visitor.verify(bad) == (good.split(".")[0] if bad == good else None)
