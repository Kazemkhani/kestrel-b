"""The /ship-quote route and its form checks."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from server.app import app
from shipping.places import BadInput, parse

BAND = "STAND-IN DATA, NOT A RESULT"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    return TestClient(app)


def test_bare_page_is_the_form(client):
    r = client.get("/ship-quote")
    assert r.status_code == 200
    assert 'data-test="ship-form"' in r.text and 'data-test="results"' not in r.text
    for town in ("Liwa", "Mezaira&#x27;a", "Madinat Zayed", "Ghayathi"):
        assert town in r.text


def test_quotes_offline_label_every_price_and_show_the_band(client):
    r = client.get("/ship-quote", params={"town": "liwa", "city": "dubai", "kg": "2"})
    assert r.status_code == 200
    prices = r.text.count('data-test="price"')
    assert prices == 4
    assert r.text.count('data-test="test-price"') == prices
    assert r.text.count("test price /") == prices
    assert BAND in r.text
    assert "not live" in r.text
    assert r.headers["cache-control"] == "no-store"


def test_not_available_from_this_town(client):
    r = client.get("/ship-quote", params={"town": "ghayathi", "city": "abu-dhabi", "kg": "5"})
    assert r.status_code == 200
    assert r.text.count("not available from this town") == 2
    assert r.text.count('data-test="price"') == 2


@pytest.mark.parametrize(
    "params",
    [
        {"town": "dubai", "city": "dubai", "kg": "2"},
        {"town": "liwa", "city": "paris", "kg": "2"},
        {"town": "liwa", "city": "dubai", "kg": "0.5"},
        {"town": "liwa", "city": "dubai", "kg": "6"},
        {"town": "liwa", "city": "dubai", "kg": "two"},
        {"town": "liwa", "city": "dubai", "kg": "nan"},
        {"town": "liwa"},
    ],
)
def test_bad_values_answer_400_with_the_form_and_no_prices(client, params):
    r = client.get("/ship-quote", params=params)
    assert r.status_code == 400
    assert 'data-test="input-error"' in r.text and 'data-test="price"' not in r.text


def test_typed_values_are_escaped(client):
    r = client.get("/ship-quote", params={"town": "liwa", "city": "dubai", "kg": '"><script>alert(1)</script>'})
    assert r.status_code == 400 and "<script>alert" not in r.text


def test_page_asks_for_nothing_from_another_address(client):
    html = client.get("/ship-quote", params={"town": "liwa", "city": "dubai", "kg": "1"}).text
    assert not re.search(r'(src|href|action)="(https?:)?//', html)


def test_page_carries_the_footer_and_says_silah_does_not_carry_parcels(client):
    html = client.get("/ship-quote").text
    assert "Not a service of any government body, the festival or the sponsor." in html
    assert "Silah does not book, carry or take payment for parcels." in html


def test_parse_rounds_weight_and_keeps_the_limits():
    assert parse("liwa", "dubai", "1").kg == 1.0
    assert parse("liwa", "dubai", "4.96").kg == 5.0
    assert parse("mezairaa", "al-ain", 5).town_name == "Mezaira'a"
    for kg in ("0.99", "5.01", "inf", ""):
        with pytest.raises(BadInput):
            parse("liwa", "dubai", kg)


def test_offline_not_available_says_it_is_invented(client):
    html = client.get("/ship-quote", params={"town": "ghayathi", "city": "dubai", "kg": "2"}).text
    assert html.count("not the carrier&#x27;s real coverage") == 2
