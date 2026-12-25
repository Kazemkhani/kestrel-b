"""WP-13 unit 1: the sample shop page /s/000 (Umm Hamad's Dates, Liwa, invented) and its order page /o/000."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import order, ratelimit, registry, visitor
from server.app import app

ROOT = Path(__file__).resolve().parents[2]
BAND = "STAND-IN DATA, NOT A RESULT"  # removed from every page on 16 Dec 2026 (owner's decision)
NAME = "Umm Hamad's Dates, Liwa"
SAMPLE = "Sample shop, made for the Tatweer Hackathon."
LONG_DIGITS = re.compile(r"[0-9]{9,}")


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(ROOT / "tests" / "fixtures" / "registry.test.json"))
    registry.clear_cache()
    ratelimit.reset()
    yield TestClient(app)
    registry.clear_cache()
    ratelimit.reset()


def test_s_000_is_the_sample_shop_with_no_band_and_one_footer_line(client):
    r = client.get("/s/000")
    assert r.status_code == 200
    assert BAND not in r.text
    assert 'data-test="shop"' in r.text
    assert r.text.count('data-test="foot"') == 1
    assert SAMPLE in r.text


def test_s_000_in_english_reads_like_a_real_shop(client):
    r = client.get("/s/000?lang=en")
    assert 'lang="en"' in r.text
    assert NAME in r.text
    seen = re.sub(r"<[^>]+>", " ", re.sub(r"<script>.*?</script>", " ", r.text, flags=re.S))  # what a visitor sees
    seen = re.sub(r"\s+", " ", seen)
    for price in ("35 AED", "30 AED", "20 AED", "Ask for the price"):
        assert price in seen
    for gone in ("S-00", "Stall S-00", "Stand-in", "STAND-IN", "Experimental Market", "estimate:", "not by the seller",
                 "ElevenLabs", "demo", "About this prototype"):
        assert gone not in seen, gone
    assert "Hear this shop in your language" in r.text


def test_s_000_in_arabic_is_right_to_left(client):
    r = client.get("/s/000?lang=ar")
    assert 'lang="ar"' in r.text
    assert 'dir="rtl"' in r.text
    assert ">اطلب<" in r.text and "اطلب عبر واتساب" not in r.text  # her order page offers both ways
    assert "تمور أم حمد، ليوا" in r.text
    assert "متجر نموذجي، صُنع لهاكاثون تطوير." in r.text
    assert BAND not in r.text


def test_order_button_goes_to_the_tap_route_never_to_whatsapp(client):
    r = client.get("/s/000")
    assert 'action="/o/000"' in r.text
    assert "wa.me" not in r.text


def test_page_holds_no_long_digit_run(client):
    for lang in ("en", "ar"):
        assert not LONG_DIGITS.search(client.get(f"/s/000?lang={lang}").text)


def test_o_000_shows_the_arabic_order_text_and_is_not_a_redirect(client):
    r = client.get("/o/000?p=khalas-dates", follow_redirects=False)
    assert r.status_code == 200
    links = re.findall(r'https://wa\.me/[^"]*', r.text)
    assert links and all(link.startswith("https://wa.me/?text=") for link in links)  # no number: he sends it to himself
    assert BAND not in r.text
    assert "Your order is ready to send." in r.text
    assert "Sample shop: send it to yourself to see it." in r.text
    assert "nothing is sent" not in r.text  # the page now opens WhatsApp
    assert "send-btn" not in r.text and "ticks" not in r.text  # no painted send button, no delivery ticks
    assert NAME in r.text
    assert "رأيت منتجاتكم في ليوا" in r.text
    assert "السلام عليكم" in r.text
    assert re.search(r"S00-[2-9A-HJ-NP-Z]{6}(?![2-9A-Z])", r.text)
    unsigned = re.sub(r'((?:[?&;]s=|data-sig="))[0-9a-f]{32}', r"\1", r.text)  # the order code's signature: random hex, by chance 9 digits
    assert not LONG_DIGITS.search(re.sub(r"%[0-9A-F]{2}", "", unsigned))


def test_several_boxes_become_one_list_one_total_and_one_message(client, monkeypatch):
    taps = count_taps(monkeypatch)
    r = client.get("/o/000?i=khalas-dates:2,date-syrup:1,luqaimat:3&lang=en")
    assert r.status_code == 200
    text = re.search(r'data-test="order-text">(.*?)</p>', r.text, re.S).group(1)
    for line in ("2 × تمر خلاص، العلبة كيلو", "1 × دبس تمر، القارورة", "3 × اللقيمات (كم السعر؟)", "المجموع: 90 درهم، بدون التوصيل"):
        assert line in text
    assert "<bdi>70 AED</bdi>" in r.text and "<span>Total</span><bdi>90 AED<small>+ Ask for the price</small></bdi>" in r.text
    from urllib.parse import unquote

    link = re.search(r'href="https://wa\.me/\?text=([^"]*)"', r.text).group(1)
    assert unquote(link) == re.sub(r"</?(bdi|b)>", "", text)  # what he reads is what WhatsApp opens with
    assert len(taps) == 1 and taps[0]["product_id"] == "khalas-dates"  # one order, one tap


@pytest.mark.parametrize("query", ["i=khalas-dates:0", "i=khalas-dates:21", "i=khalas-dates:-1", "i=khalas-dates", "i=camel:1",
                                   "i=khalas-dates:1,camel:1", "i=khalas-dates:1.5", "i=,", "i=&p="])
def test_a_wrong_list_is_the_unknown_product_page_never_a_guess(client, query):
    r = client.get(f"/o/000?{query}")
    assert r.status_code == 404 and "wa.me" not in r.text


def test_the_same_order_in_another_language_keeps_its_code_and_is_one_tap(client, monkeypatch):
    taps = count_taps(monkeypatch)
    first = client.get("/o/000?i=date-syrup:2&lang=en").text
    code = re.search(r'data-code="(S00-[2-9A-HJ-NP-Z]{6})"', first).group(1)
    arabic = re.search(r'<a href="([^"]+)" lang="ar"', first).group(1).replace("&amp;", "&")
    assert re.fullmatch(rf"/o/000\?i=date-syrup:2&c={code}&s=[0-9a-f]{{32}}&lang=ar", arabic)
    assert code in client.get(arabic).text and len(taps) == 1


def test_a_code_somebody_chose_for_the_buyer_is_never_used(client, monkeypatch):
    """A stranger who chose the buyer's order code could open /o/<code> and follow the order."""
    taps = count_taps(monkeypatch)
    mine = client.get("/o/000?i=date-syrup:2").text
    code, sig = (re.search(rf'data-{k}="([^"]+)"', mine).group(1) for k in ("code", "sig"))
    other = code[:-1] + ("A" if code[-1] != "A" else "B")
    s91 = visitor.sign_order("S91-ABCDEF", client.cookies.get(visitor.COOKIE).split(".")[0], "S-91")
    stranger = visitor.sign_order(code, "f" * 16, "S-00")
    for c, s in ((code, None), (code, ""), (code, "x"), (code, "\u00e9" * 32), (code, stranger), (other, sig), ("S91-ABCDEF", s91)):
        r = client.get("/o/000", params={"i": "date-syrup:2", "c": c, **({"s": s} if s is not None else {})})
        assert r.status_code == 200 and "wa.me" in r.text and c not in r.text  # the order goes through, with a new code
    assert len(taps) == 8  # each is counted like any tap
    assert client.get(f"/o/000?i=date-syrup:2&c={code}&s={sig}").text.count(code) > 0 and len(taps) == 8


def test_o_000_with_an_unknown_product_is_a_plain_404(client):
    r = client.get("/o/000?p=camel", follow_redirects=False)
    assert r.status_code == 404
    assert "wa.me" not in r.text


def test_sticker_outside_the_range_is_404(client):
    assert client.get("/s/061").status_code == 404
    assert client.get("/s/abc").status_code == 404
    assert client.get("/s/0001").status_code == 404


def test_unbound_sticker_is_not_in_use_and_shows_no_seller(client):
    r = client.get("/s/005")
    assert r.status_code == 200
    assert "This sticker is not yet in use" in r.text
    assert "S-00" not in r.text


def test_closed_seller_shows_closed_never_another_seller(client):
    r = client.get("/s/002")
    assert r.status_code == 200
    assert "This seller's page is closed" in r.text
    assert NAME not in r.text


def test_bound_sticker_reads_the_catalogue(client):
    r = client.get("/s/001")
    assert r.status_code == 200
    assert NAME in r.text
    assert 'action="/o/001"' in r.text
    assert SAMPLE not in r.text  # a sticker in use is not the sample shop


def test_a_real_sticker_whose_number_is_the_placeholder_is_an_apology_never_whatsapp(client):
    r = client.get("/o/001?p=khalas-dates", follow_redirects=False)
    assert r.status_code == 503
    assert "wa.me" not in r.text
    assert "971000000000" not in r.text


def test_version_json_is_a_local_placeholder(client):
    r = client.get("/version.json")
    assert r.status_code == 200
    assert "commit" in r.json()


def test_order_page_still_shows_the_arabic_text_if_code_generation_fails(client, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("no code")

    monkeypatch.setattr(order, "make_order_code", broken)
    r = client.get("/o/000?p=khalas-dates", follow_redirects=False)
    assert r.status_code == 200
    assert "السلام عليكم" in r.text
    assert "أرغب في طلب" in r.text
    assert "رمز الطلب" not in r.text  # no code, so no empty line for one


def test_shop_page_issues_a_signed_visitor_cookie(client):
    r = client.get("/s/000")
    value = r.cookies.get(visitor.COOKIE)
    assert value and visitor.verify(value)
    assert "httponly" in r.headers["set-cookie"].lower()


def count_taps(monkeypatch):
    taps = []
    monkeypatch.setattr(order, "on_tap", lambda **kw: taps.append(kw))
    return taps


def set_clock(monkeypatch, t):
    monkeypatch.setattr(visitor, "clock", lambda: t)


T0 = 1_800_000_000


def test_a_new_cookie_taps_in_the_unsigned_bucket_until_it_is_30_seconds_old(client, monkeypatch):
    set_clock(monkeypatch, T0)
    client.get("/s/000")
    client.get("/o/000?p=khalas-dates")
    assert ratelimit._unsigned.hits("000") == 1
    assert ratelimit._signed.size() == 0
    set_clock(monkeypatch, T0 + visitor.MIN_AGE_SECONDS)
    client.get("/o/000?p=khalas-dates")
    assert ratelimit._unsigned.hits("000") == 1
    assert ratelimit._signed.size() == 1


def test_page_renders_with_the_order_text_while_every_limiter_is_exhausted(client, monkeypatch):
    taps = count_taps(monkeypatch)
    set_clock(monkeypatch, T0)
    client.get("/s/000")  # receives a signed visitor cookie
    set_clock(monkeypatch, T0 + visitor.MIN_AGE_SECONDS)
    for _ in range(ratelimit.VISITOR_LIMIT):
        assert client.get("/o/000?p=khalas-dates").status_code == 200
    assert len(taps) == ratelimit.VISITOR_LIMIT
    for _ in range(ratelimit.UNSIGNED_LIMIT):
        ratelimit.count_tap("000", None)
    monkeypatch.setattr(ratelimit, "count_tap", lambda sticker, vid: False)
    for _ in range(5):
        r = client.get("/o/000?p=khalas-dates")
        assert r.status_code == 200
        assert "السلام عليكم" in r.text
        assert "أرغب في طلب" in r.text
        assert 'data-test="order-text"' in r.text
    assert len(taps) == ratelimit.VISITOR_LIMIT  # over the limit: shown, not counted


def test_forged_cookies_never_lock_out_a_signed_visitor(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    ratelimit.reset()
    taps = count_taps(monkeypatch)
    forger = TestClient(app, cookies={visitor.COOKIE: "0123456789abcdef.forged"})
    for _ in range(ratelimit.UNSIGNED_LIMIT + 20):
        assert forger.get("/o/000?p=khalas-dates").status_code == 200
    assert len(taps) == ratelimit.UNSIGNED_LIMIT
    set_clock(monkeypatch, T0)
    real = TestClient(app)
    real.get("/s/000")
    set_clock(monkeypatch, T0 + visitor.MIN_AGE_SECONDS)
    assert real.get("/o/000?p=khalas-dates").status_code == 200
    assert len(taps) == ratelimit.UNSIGNED_LIMIT + 1
    ratelimit.reset()


def test_uncounted_taps_never_fill_the_code_store(client, monkeypatch):
    monkeypatch.setattr(ratelimit, "count_tap", lambda sticker, vid: False)
    before = order.recent_count()
    for _ in range(200):
        r = client.get("/o/000?p=khalas-dates")
        assert r.status_code == 200
        assert re.search(r"S00-[2-9A-HJ-NP-Z]{6}", r.text)
    assert order.recent_count() == before


def test_a_counted_tap_stores_its_code(client):
    before = order.recent_count()
    client.get("/o/000?p=khalas-dates")
    assert order.recent_count() == before + 1


@pytest.mark.parametrize("header", [("Sec-Purpose", "prefetch"), ("Sec-Purpose", "prefetch;prerender"), ("Purpose", "prefetch")])
def test_a_prefetched_tap_shows_the_order_text_but_is_never_counted(client, header, monkeypatch):
    counted = []
    monkeypatch.setattr(ratelimit, "count_tap", lambda *a: counted.append(a) or True)
    r = client.get("/o/000?p=khalas-dates", headers={header[0]: header[1]}, follow_redirects=False)
    assert r.status_code == 200 and "S00-" in r.text
    assert counted == []
    client.get("/o/000?p=khalas-dates", follow_redirects=False)
    assert len(counted) == 1


def test_online_with_no_private_bucket_is_an_apology_never_not_in_use(monkeypatch):
    monkeypatch.delenv("OFFLINE", raising=False)
    monkeypatch.delenv("SILAH_REGISTRY_PATH", raising=False)
    monkeypatch.delenv("SILAH_PRIVATE_BUCKET", raising=False)
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    registry.clear_cache()
    try:
        r = TestClient(app).get("/s/005")
        assert r.status_code == 503
        assert "not yet in use" not in r.text
    finally:
        registry.clear_cache()
