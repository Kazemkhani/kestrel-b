"""The digital twin (server/twin.py): one order seen from her basic phone and her customer's smartphone, on its
own page, /twin (it left the home page on 23 Dec 2026), in English and Arabic."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import catalogue, registry, shop, twin
from server.app import app

ROOT = Path(__file__).resolve().parents[2]
# Works today: a shop opens in the buyer's language (the sample shop does, live).
# In testing: the sticker itself, because no printed number opens a shop yet (checked live, 23 Dec 2026), and
# everything on this route that needs a call or a stored order (JUDGES.md section 1).
TODAY = {5}
COMING = {1, 2, 3, 4, 6, 7, 8}


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(ROOT / "tests" / "fixtures" / "registry.test.json"))
    registry.clear_cache()
    yield TestClient(app)
    registry.clear_cache()


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_twin_page_has_eight_steps_each_marked_today_or_in_testing(client, lang):
    r = client.get(f"/twin?lang={lang}")
    assert r.status_code == 200
    assert f'<html lang="{lang}" dir="{"rtl" if lang == "ar" else "ltr"}">' in r.text
    steps = re.findall(r'<button type="button" class="tw-step (today|coming)" data-go="(\d)"', r.text)
    assert [int(n) for _, n in steps] == list(range(1, 9))
    assert {int(n) for state, n in steps if state == "today"} == TODAY
    assert {int(n) for state, n in steps if state == "coming"} == COMING
    assert 'data-test="twin"' in r.text and "/shop/twin.js" in r.text
    assert r.text.count('data-test="foot"') == 1


def test_the_customer_phone_shows_the_real_shop_and_order():
    html = twin.render_twin("en")
    seller = catalogue.standin_seller()
    for code in ("ml", "hi", "ur"):
        assert f'data-blang="{code}"' in html
        for product in seller["products"]:
            assert shop.esc(shop.product_name(product, code)) in html
        assert shop.esc(twin.phone_words()[code]["st_waiting"]) in html  # his order page's own words
    assert twin.EXAMPLE_CODE in html


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_a_basic_phone_seller_gets_no_whatsapp(client, lang):
    """One seller takes orders one way: on her WhatsApp, or by Silah's call. The twin shows the call."""
    text = client.get(f"/twin?lang={lang}").text
    assert "WhatsApp" not in text and "واتساب" not in text and "واٹس ایپ" not in text


def test_her_words_on_the_call_are_her_voice_notes_words():
    """What she says on the first call comes from her own voice note's transcript."""
    said = [line for line in twin.words()["ar"]["say"] if line[0] == "her" and line[1] == 2][0][2]
    transcript = catalogue.standin_seller()["transcript_ar"]
    assert said.split("،")[0] in transcript  # "عندنا تمر خلاص من مزرعتنا"


def test_every_product_in_the_card_was_said_on_the_call():
    """Step 3 shows her words as a shop: a product or a price she did not say would look invented by the AI."""
    from onboard import numbers

    said = [line for line in twin.words()["ar"]["say"] if line[0] == "her" and line[1] == 2][0][2]
    gloss = [line for line in twin.words()["en"]["say"] if line[0] == "her" and line[1] == 2][0][2].lower()
    for p in catalogue.standin_seller()["products"]:
        assert p["quotes"]["name"].removeprefix("تمر ").removeprefix("ال") in said, p["product_id"]
        if p["price"]["value"] is not None:
            price = int(p["price"]["value"])
            assert price in numbers.numbers_in_arabic(said), p["product_id"]
    for word in ("khalas", "fard", "syrup", "luqaimat", "price to agree"):
        assert word in gloss


def test_the_buyer_is_never_told_the_seller_will_call_him(client):
    """She never receives his number on the basic-phone route."""
    for path in ("/twin", "/"):
        assert "She will call him" not in client.get(path).text
    assert "The Silah team will contact him about delivery." in client.get("/twin").text


def test_silah_says_it_is_an_ai_and_the_call_is_recorded_first():
    first = next(line for line in twin.words()["en"]["say"] if line[0] == "silah")
    assert "AI" in first[2] and "recorded" in first[2]


def test_english_and_arabic_have_the_same_words():
    w = twin.words()
    assert set(w["en"]) == set(w["ar"])
    assert len(w["en"]["steps"]) == len(w["ar"]["steps"]) == twin.STEPS
    assert [s[2] for s in w["en"]["steps"]] == [s[2] for s in w["ar"]["steps"]]


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_twin_left_the_home_page_and_keeps_its_own_address(client, lang):
    """23 Dec 2026: the home page plays the call itself; /twin stays, with no link from home."""
    text = client.get(f"/?lang={lang}").text
    assert 'data-test="twin"' not in text and "/twin" not in text
    assert client.get(f"/twin?lang={lang}").text.count('data-test="twin"') == 1


def test_the_twin_names_no_real_person_and_shows_no_stand_in_words(client):
    seen = re.sub(r"<[^>]+>", " ", client.get("/twin").text)
    for gone in ("stand-in", "Stand-in", "demo", "S-00"):
        assert gone not in seen
