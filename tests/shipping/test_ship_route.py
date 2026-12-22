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


def test_quotes_offline_label_every_price(client):
    r = client.get("/ship-quote", params={"go": "1", "town": "liwa", "city": "dubai", "kg": "2"})
    assert r.status_code == 200
    prices = r.text.count('data-test="price"')
    assert prices == 4
    assert r.text.count('data-test="test-price"') == prices
    assert r.text.count(">test price</span>") == prices
    assert BAND not in r.text  # no band on any page since 16 Dec 2026
    assert "not live" in r.text
    assert r.headers["cache-control"] == "no-store"


def test_not_available_from_this_town(client):
    r = client.get("/ship-quote", params={"go": "1", "town": "ghayathi", "city": "abu-dhabi", "kg": "5"})
    assert r.status_code == 200
    assert r.text.count("not available from this town") == 2
    assert r.text.count('data-test="price"') == 2


@pytest.mark.parametrize(
    "params",
    [
        {"go": "1", "town": "dubai", "city": "dubai", "kg": "2"},
        {"go": "1", "town": "liwa", "city": "paris", "kg": "2"},
        {"go": "1", "town": "liwa", "city": "dubai", "kg": "0.5"},
        {"go": "1", "town": "liwa", "city": "dubai", "kg": "6"},
        {"go": "1", "town": "liwa", "city": "dubai", "kg": "two"},
        {"go": "1", "town": "liwa", "city": "dubai", "kg": "nan"},
        {"go": "1", "town": "liwa"},
    ],
)
def test_bad_values_answer_400_with_the_form_and_no_prices(client, params):
    r = client.get("/ship-quote", params=params)
    assert r.status_code == 400
    assert 'data-test="input-error"' in r.text and 'data-test="price"' not in r.text


def test_typed_values_are_escaped(client):
    r = client.get("/ship-quote", params={"go": "1", "town": "liwa", "city": "dubai", "kg": '"><script>alert(1)</script>'})
    assert r.status_code == 400 and "<script>alert" not in r.text


def test_page_asks_for_nothing_from_another_address(client):
    html = client.get("/ship-quote", params={"go": "1", "town": "liwa", "city": "dubai", "kg": "1"}).text
    assert not re.search(r'(src|href|action)="(https?:)?//', html)


def test_page_carries_the_footer_and_says_silah_does_not_carry_parcels(client):
    html = client.get("/ship-quote").text
    assert "Made for the Tatweer Hackathon." in html
    assert "Silah does not book, carry or take payment for parcels." in html


def test_parse_rounds_weight_and_keeps_the_limits():
    assert parse("liwa", "dubai", "1").kg == 1.0
    assert parse("liwa", "dubai", "4.96").kg == 5.0
    assert parse("mezairaa", "al-ain", 5).town_name == "Mezaira'a"
    for kg in ("0.99", "5.01", "inf", ""):
        with pytest.raises(BadInput):
            parse("liwa", "dubai", kg)


def test_offline_not_available_is_said_to_be_invented_in_the_about_panel(client):
    html = client.get("/ship-quote", params={"go": "1", "town": "ghayathi", "city": "dubai", "kg": "2"}).text
    about = html.split('data-test="about"')[1]
    assert "invented to show that case" in about and "real coverage" in about
    liwa = client.get("/ship-quote", params={"go": "1", "town": "liwa", "city": "dubai", "kg": "2"}).text
    assert "invented to show that case" not in liwa  # said only when the page shows that case


def test_arabic_page_is_right_to_left_and_says_everything_in_arabic(client):
    r = client.get("/ship-quote", params={"go": "1", "town": "ghayathi", "city": "dubai", "kg": "2", "lang": "ar"})
    assert r.status_code == 200
    assert '<html lang="ar" dir="rtl">' in r.text
    assert r.text.count(">سعر تجريبي</span>") == r.text.count('data-test="price"') == 2
    assert r.text.count('data-test="not-available">غير متاح من هذه البلدة') == 2
    assert "ترجمة آلية" in r.text  # machine translated, in the about panel
    assert "not available from this town" not in r.text


def test_unknown_language_falls_back_to_english(client):
    assert '<html lang="en" dir="ltr">' in client.get("/ship-quote", params={"lang": "xx"}).text


def test_language_switch_keeps_the_question(client):
    html = client.get("/ship-quote", params={"go": "1", "town": "liwa", "city": "muscat", "kg": "3"}).text
    link = re.search(r'<a class="bar-link" href="([^"]+)"[^>]*data-test="lang-switch"', html).group(1)
    assert link == "/ship-quote?town=liwa&amp;city=muscat&amp;kg=3&amp;lang=ar&amp;go=1"


@pytest.mark.parametrize("city,country", [("riyadh", "Saudi Arabia"), ("muscat", "Oman"), ("doha", "Qatar"), ("manama", "Bahrain"), ("kuwait-city", "Kuwait")])
def test_a_neighbouring_country_gets_prices_and_says_duties_are_not_included(client, city, country):
    html = client.get("/ship-quote", params={"go": "1", "town": "liwa", "city": city, "kg": "2"}).text
    assert html.count('data-test="price"') == 4
    assert f"{country}. Duties and taxes not included." in html
    about = html.split('data-test="about"')[1]
    assert "100 AED for customs" in about and "customs and food rules" in about


def test_inside_the_uae_there_is_no_customs_line(client):
    html = client.get("/ship-quote", params={"go": "1", "town": "liwa", "city": "dubai", "kg": "2"}).text
    assert 'data-test="abroad"' not in html and "for customs" not in html


def test_destinations_are_grouped_by_country_uae_first(client):
    html = client.get("/ship-quote").text
    labels = re.findall(r'<optgroup label="([^"]+)"', html)
    assert labels == ["United Arab Emirates", "Saudi Arabia", "Oman", "Qatar", "Bahrain", "Kuwait"]


def test_weight_is_five_chips_and_a_typed_weight_gets_its_own(client):
    html = client.get("/ship-quote").text
    assert re.findall(r'name="kg" value="([^"]+)"', html) == ["1", "2", "3", "4", "5"]
    odd = client.get("/ship-quote", params={"go": "1", "town": "liwa", "city": "dubai", "kg": "2.5"}).text
    assert 'name="kg" value="2.5" checked' in odd


def test_a_bad_value_is_explained_in_the_page_language(client):
    r = client.get("/ship-quote", params={"go": "1", "town": "liwa", "city": "paris", "kg": "2", "lang": "ar"})
    assert r.status_code == 400 and "اختر وجهة من القائمة." in r.text


@pytest.mark.parametrize("path", ["/", "/sellers", "/twin", "/s/000", "/o/000?p=khalas-dates"])
@pytest.mark.parametrize("lang", ["en", "ar", "hi", "ur", "ml", "ru", "zh"])
def test_no_page_links_to_the_invented_prices_or_names_a_carrier(client, path, lang):
    """23 Dec 2026: every price /ship-quote can show today is invented, under four real carriers' names. The code
    stays; no page a visitor or a judge walks through leads there."""
    html = client.get(path + ("&" if "?" in path else "?") + f"lang={lang}").text
    assert "ship-quote" not in html
    for carrier in ("Aramex", "DHL", "FedEx", "UPS"):
        assert carrier not in html, carrier


@pytest.mark.parametrize("query", ["", "?town=liwa&city=dubai&kg=2&go=1", "?town=liwa&city=riyadh&kg=2&lang=ar&go=1"])
def test_the_page_is_switched_off_on_the_site(client, monkeypatch, query):
    monkeypatch.delenv("SILAH_SHIP_QUOTE")
    r = client.get("/ship-quote" + query)
    assert r.status_code == 404
    for word in ("Aramex", "DHL", "FedEx", "UPS", "AED"):
        assert word not in r.text, word


def test_no_deploy_script_switches_it_on():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    for f in [root / "Dockerfile", root / "scripts" / "deploy.sh", *(root / ".github").rglob("*.yml")]:
        assert "SILAH_SHIP_QUOTE" not in f.read_text(encoding="utf-8"), f


def test_the_page_itself_says_the_example_prices_are_invented(client):
    from shipping.page import WORDS

    assert "one we invented" in WORDS["en"]["about_connect"] and "اخترعناه" in WORDS["ar"]["about_connect"]


def test_a_link_only_fills_in_the_form_and_prices_wait_for_the_button(client):
    r = client.get("/ship-quote", params={"town": "liwa", "city": "muscat", "kg": "3"})
    assert r.status_code == 200
    assert 'data-test="results"' not in r.text and 'data-test="price"' not in r.text
    assert 'value="liwa" selected' in r.text and 'value="muscat" selected' in r.text
    assert 'name="kg" value="3" checked' in r.text
    assert 'name="go" value="1" data-test="ship-go"' in r.text


def test_a_link_with_bad_values_shows_the_form_without_an_error(client):
    r = client.get("/ship-quote", params={"town": "liwa", "city": "paris", "kg": "9"})
    assert r.status_code == 200 and 'data-test="input-error"' not in r.text


def test_language_switch_before_asking_does_not_ask(client):
    html = client.get("/ship-quote", params={"town": "liwa", "city": "dubai", "kg": "2"}).text
    link = re.search(r'<a class="bar-link" href="([^"]+)"[^>]*data-test="lang-switch"', html).group(1)
    assert "go=1" not in link
