"""The home page (/), the sellers page (/sellers) and the shared brand: what each screen must say and link to, in
English and Arabic; what may be said about Silah's call before and after the first real one; one footer line; numbers
with their sources; the AI named where it is; and the delivery rules (gzip for text, a day's cache for pictures)."""

import json
import re
from html import unescape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import catalogue, home, registry, shop
from server.app import app

ROOT = Path(__file__).resolve().parents[2]
BAND = "STAND-IN DATA, NOT A RESULT"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(ROOT / "tests" / "fixtures" / "registry.test.json"))
    registry.clear_cache()
    yield TestClient(app)
    registry.clear_cache()


def seen(html: str) -> str:
    """The words a visitor reads: no head, scripts, styles or tags."""
    body = re.sub(r"<(script|style|svg|noscript)\b.*?</\1>", " ", html[html.index("<body"):], flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", body)))


def section(html: str, name: str) -> str:
    return re.search(rf'<section [^>]*data-test="{name}".*?</section>', html, re.S).group(0)


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_story_has_its_seven_parts_in_order(client, lang):
    """The phone, the visits, one price and the AI, the sticker, the scan, whose words, free."""
    r = client.get(f"/?lang={lang}")
    assert r.status_code == 200
    parts = re.findall(r'<section [^>]*data-test="([a-z-]+)"', r.text)
    assert parts == ["ch-hero", "ch-pain", "ch-ai", "ch-sticker", "ch-scan", "leader", "ch-end"]
    assert f'<html lang="{lang}" dir="{"rtl" if lang == "ar" else "ltr"}">' in r.text


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_one_main_button_then_her_shop_and_sellers_last(client, lang):
    text = re.sub(r"\s+", " ", client.get(f"/?lang={lang}").text)
    hero, end = section(text, "ch-hero"), section(text, "ch-end")
    assert hero.count('class="btn') == 1 and 'data-test="home-hear"' in hero  # one action on the first screen
    assert end.count('class="btn') == 1 and text.count('class="btn') == 2
    assert f'href="/s/000?lang={lang}" data-test="home-shop"' in hero
    assert f'href="/s/000?lang={lang}" data-test="home-shop-end"' in end
    assert f'href="/sellers?lang={lang}" data-test="home-sellers"' in end
    words = home.words()[lang]
    assert words["cta"] in text and words["cta_sellers"] in text


HEADLINE = {
    "coming": {"en": "A phone call that becomes her shop.", "ar": "مكالمة واحدة تصير متجرها."},
    "today": {"en": "If her phone rings, she has a shop.", "ar": "إذا رنّ هاتفها، صار عندها متجر."},
}
LABEL = {"coming": {"en": "In rehearsal", "ar": "قيد التجربة"}, "today": {"en": "Works today", "ar": "تعمل اليوم"}}


@pytest.mark.parametrize("lang", ["en", "ar"])
@pytest.mark.parametrize("state", ["coming", "today"])
def test_the_headline_the_note_and_the_label_always_agree(client, monkeypatch, state, lang):
    """One setting changes them together, on both pages, so neither can claim more than the other."""
    monkeypatch.setattr(home, "CALL_STATE", state)
    other = "today" if state == "coming" else "coming"
    page = client.get(f"/?lang={lang}").text
    w = home.words()[lang]
    assert f"<h1>{HEADLINE[state][lang]}</h1>" in page
    assert re.search(rf'<p class="flag {state}" data-test="call-flag">{LABEL[state][lang]}</p>', page)
    assert w["home_note"][state] in section(page, "ch-hero")
    assert HEADLINE[other][lang] not in page and LABEL[other][lang] not in section(page, "ch-ai")
    assert "ehears" in w["home_note"][state] or "تجربة" in w["home_note"][state]  # the demonstration is always one
    sellers = seen(client.get(f"/sellers?lang={lang}").text)
    assert w["sellers_record"][state] in sellers and w["sellers_record"][other] not in sellers


def test_the_call_works_today_only_once_a_real_call_is_on_record():
    """CALL_STATE and the proof change in one commit: docs/proof/PHONE-LIVE-TESTS.md, "## First real call"."""
    proof = (ROOT / "docs" / "proof" / "PHONE-LIVE-TESTS.md").read_text(encoding="utf-8")
    recorded = re.search(r"^## First real call\b", proof, re.M) is not None
    assert home.CALL_STATE == ("today" if recorded else "coming")


def test_a_setting_nobody_wrote_words_for_is_an_error(monkeypatch):
    monkeypatch.setattr(home, "CALL_STATE", "soon")
    with pytest.raises(ValueError):
        home.render_home(True, "en")


def test_reading_her_an_order_by_phone_is_not_said_to_work(client):
    """No seller has been read an order by phone (JUDGES.md section 1), whatever CALL_STATE says about shops."""
    assert "Reading it to her by phone is in rehearsal." in section(client.get("/").text, "ch-scan")
    assert "قراءته لها بالهاتف فقيد التجربة" in section(client.get("/?lang=ar").text, "ch-scan")


def test_the_home_page_says_where_the_ai_is_and_that_silah_only_connects(client):
    r = client.get("/")
    ai = section(r.text, "ch-ai")
    assert "The AI listens, writes and translates." in ai
    assert "A price she did not say stays empty. Her yes puts it online." in ai
    # On a call the agent itself writes her words down, so "the AI never makes up a price" is not ours to say.
    assert "never makes up a price" not in r.text
    assert "Silah connects buyer and seller. It never takes payment." in r.text
    assert "Nowhere else" not in r.text  # the calls, the machine voices and the pictures are AI too
    assert "AI also reads the shop aloud, speaks on Silah's calls, and drew the clay pictures." in seen(r.text)


@pytest.mark.parametrize("path", ["/", "/sellers", "/twin"])
def test_no_page_promises_what_silah_does_not_do(client, path):
    """23 Dec 2026: no morning message is sent, no WhatsApp message is read, no customer list is kept, a tap is not
    an order, and she hears the Arabic only (the other six languages are never read to her)."""
    en, ar = client.get(path).text, client.get(path + "?lang=ar").text
    for never in ("Each morning", "one word on WhatsApp", "customer list", "every order", "every word first"):
        assert never not in en, never
    for never in ("كل صباح", "بكلمة واحدة", "قائمة زبائن", "كل طلب", "على كل كلمة"):
        assert never not in ar, never


@pytest.mark.parametrize("path", ["/", "/?lang=ar"])
def test_the_old_film_is_gone(client, path):
    """23 Dec 2026: it showed three carriers' prices, a morning message and a WhatsApp stop word, and no wording
    gate can read a video. A film comes back to the site only after a person has checked it frame by frame."""
    text = client.get(path).text
    assert "<video" not in text and "/shop/film" not in text
    assert client.get("/shop/film/silah-film-9x16.mp4").status_code == 404
    assert not list((ROOT / "web").rglob("*.mp4")), "a film on the site must be checked frame by frame first"


def test_the_sellers_page_says_how_a_voice_note_reaches_us_and_that_we_can_call(client, monkeypatch):
    monkeypatch.setattr(home, "CALL_STATE", "coming")
    en, ar = client.get("/sellers").text, client.get("/sellers?lang=ar").text
    assert "Today a member of our team records it with you" in en and "Send one voice note" not in en
    assert "Silah calling you for it is in rehearsal." in en and "قيد التجربة" in ar
    assert "No WhatsApp? Silah calls you with each order instead (in testing)." in en
    assert "ليس لديك واتساب؟" in ar and "قيد الاختبار" in ar


def test_maans_words_are_really_on_the_linked_page():
    """The sentence as the Abu Dhabi Media Office published it, opened again on 23 Dec 2026. The stamp and every
    quoted part of the goal must stand in it, not only in our own copy."""
    published = ("more competitive, sustainable and market-ready businesses",
                 "branding and digital marketing, artificial intelligence (AI) tools and market readiness")
    maan = home.words()["goals"][0]
    assert any(maan["stamp"] in p for p in published)
    for g in home.words()["goals"]:  # no page shows them since 23 Dec 2026; the words stay verbatim for the pitch
        assert g["stamp"] in g["goal"]
    for quoted in re.findall("“([^”]+)”", maan["goal"]):
        assert any(quoted in p for p in published), quoted


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_number_the_words_and_the_portrait_each_carry_their_source(client, lang):
    """Beside what it supports, and again in the one Sources drawer, under the same number."""
    page = client.get(f"/?lang={lang}").text
    sources, shown = home.words()["sources"], home.sources_shown(lang)
    assert shown == ("visitors", "leader_ar" if lang == "ar" else "leader", "photo")
    drawer = re.search(r'<details class="src" data-test="sources">.*?</details>', page, re.S).group(0)
    assert re.findall(r'<li><a href="([^"]+)"', drawer) == [sources[k] for k in shown]
    marks = re.findall(r'<a class="fn" href="([^"]+)"[^>]*><i>(\d)</i>', page)
    assert marks == [(sources[k], str(n)) for n, k in enumerate(shown, 1)]
    pain = section(page, "ch-pain")
    assert "700,000+" in pain and "23" in pain and sources["visitors"] in pain
    assert sources[shown[1]] in section(page, "leader") and sources["photo"] in section(page, "leader")


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_no_number_on_the_page_is_an_orphan(client, lang):
    """Every number is sourced (the visits), hers (one box and its price) or the date of the words and pictures."""
    page = seen(client.get(f"/?lang={lang}").text)
    page = page[:page.index(home.words()[lang]["sources_drawer"] + " ")]
    numbers = re.findall(r"\d[\d,]*", page)
    assert set(numbers) <= {"700,000", "23", "35", "1", "27", "2026", "2", "3"}, numbers
    assert not re.search(r"\d", re.sub(r"<li>|\s", "", seen(client.get(f"/sellers?lang={lang}").text)))  # none to source


@pytest.mark.parametrize("path", ["/", "/?lang=ar", "/sellers", "/sellers?lang=ar"])
def test_no_band_no_notes_one_footer_line_and_the_sources_drawer(client, path):
    """16 Dec 2026, owner's decision: no band, no notes panel; one small footer line. The home page keeps its
    sources in one drawer; the sellers page shows no number, so it has none (the test above holds it to that)."""
    r = client.get(path)
    assert BAND not in r.text
    assert "About this prototype" not in r.text and "عن هذا النموذج التجريبي" not in r.text
    assert r.text.count('data-test="foot"') == 1
    assert r.text.count('data-test="sources"') == (0 if path.startswith("/sellers") else 1)
    for gone in ("stand-in", "Stand-in", "demo", "S-00", "تجريبي"):
        assert gone not in seen(r.text), gone


def play_data(html: str) -> dict:
    return json.loads(re.search(r"window\.DATA = (\{.*?\});\s*</script>", html, re.S).group(1))


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_page_shows_the_products_real_output(client, lang):
    """The sentence, the price and the shop that builds itself come from the sample seller's own record."""
    html = client.get(f"/?lang={lang}").text
    seller = catalogue.standin_seller()
    first = seller["products"][0]
    ai = section(html, "ch-ai")
    said = re.search(r'<p class="says"[^>]*>(.*?)</p>', ai, re.S).group(1)
    assert f'<b>{first["quotes"]["price"]}</b>' in said
    assert re.sub(r"<[^>]+>", "", said) in seller["transcript_ar"]  # her sentence, uncut and unaltered
    assert f'<bdi>{shop.number_text(first["price"]["value"])}</bdi>' in ai
    data = play_data(html)
    assert [(p["id"], p["price"]["value"], p["price_quote"]) for p in data["prods"]] == [
        (p["product_id"], p["price"]["value"], p["quotes"]["price"]) for p in seller["products"]]
    assert len(data["langs"]) == 7
    for code in shop.LANGS:
        assert f'href="/s/000?lang={code}" lang="{code}"' in section(html, "ch-scan")


def test_the_demonstration_says_what_it_is_for_as_long_as_it_plays(client):
    note = play_data(client.get("/").text)["note"]
    assert note == ["Rehearsal. Sample seller, machine voice.", "تجربة. بائعة نموذجية، صوت آلي."]


def test_every_word_she_is_shown_saying_is_in_her_voice_note():
    plain = lambda t: re.sub(r"[\s،.؟]+", " ", t).replace("أبو ظبي", "أبوظبي").strip()  # noqa: E731
    v, transcript = home.voice(), plain(catalogue.standin_seller()["transcript_ar"])
    assert plain(" ".join(v["said"]["ar"])) == transcript
    assert len(v["phrases"]) == len(v["said"]["ar"])
    assert all(a < b for a, b, _ in v["phrases"])
    assert {p for _, _, p in v["phrases"] if p} == {p["product_id"] for p in catalogue.standin_seller()["products"]}


def test_the_page_works_without_a_script(client):
    """The button needs one, so it is hidden without it and her voice note plays from the browser's own player."""
    html = client.get("/").text
    without = " ".join(re.findall(r"<noscript\b.*?</noscript\s*>", html, re.S))
    assert "[data-hear]" in without and "display: none" in without
    assert "<audio" in without and "controls" in without and "/shop/standin/S-00/voice.mp3" in without


def test_the_voice_quote_is_the_voice_notes_own_words():
    script = json.loads((ROOT / "fixtures/inputs/voice/S-00/script.json").read_text(encoding="utf-8"))["text_ar"]
    assert home.words()["voice_quote_ar"].rstrip(".") in script


def test_home_words_have_the_same_keys_in_english_and_arabic():
    words = home.words()
    assert set(words["en"]) == set(words["ar"])


def test_an_unknown_language_falls_back_to_english(client):
    assert '<html lang="en"' in client.get("/?lang=xx").text


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_sellers_page_has_three_steps_the_terms_and_the_demo_shop(client, lang):
    r = client.get(f"/sellers?lang={lang}")
    assert r.status_code == 200
    steps = re.search(r'data-test="seller-steps">(.*?)</ol>', r.text, re.S).group(1)
    assert steps.count("<li>") == 3
    assert f'href="/s/000?lang={lang}" data-test="sellers-shop"' in re.sub(r"\s+", " ", r.text)
    for term in home.words()[lang]["sellers_terms"]:
        assert term in r.text


@pytest.mark.parametrize("path", ["/", "/sellers", "/s/000?lang=en", "/o/000?p=khalas-dates&lang=en", "/s/999"])
def test_every_page_wears_the_same_header_and_brand(client, path):
    r = client.get(path)
    assert r.text.count('data-test="bar"') == 1 and r.text.count('data-test="mark"') == 1
    assert "/shop/brand/brand.css" in r.text
    # reduced motion is respected: by the page's motion switch, or by the shared base style it links
    linked = [(ROOT / "web" / css.lstrip("/")).read_text(encoding="utf-8")
              for css in re.findall(r'<link rel="stylesheet" href="([^"]+)"', r.text)]
    assert any("prefers-reduced-motion" in text for text in [r.text, *linked])


def test_the_home_page_loads_no_animation_library(client):
    """23 Dec 2026: GSAP and Rough Notation leave the home page (only /sellers may still use them)."""
    text = client.get("/").text
    assert "/vendor/" not in text and "story.js" not in text and "art.js" not in text and "shop.css" not in text


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_new_picture_of_umm_hamad_is_the_only_one(client, lang):
    """The older stills show hair under her shayla. The two pages use the corrected picture and no other."""
    for path in ("/", "/sellers"):
        text = client.get(f"{path}?lang={lang}").text
        assert not re.search(r"umm-hamad-(home|stall)", text), path


@pytest.mark.parametrize("path", ["/", "/sellers", "/s/000"])
def test_no_page_loads_a_script_or_style_from_another_address(client, path):
    r = client.get(path)
    assert not re.search(r'<(script|link)[^>]+(src|href)="(https?:)?//', r.text)


def web_files():
    """The delivery rules around the files in web/ itself, so a stale dist/ left by an old build cannot hide a
    missing rule (the server prefers dist/site when it exists)."""
    from starlette.applications import Starlette
    from starlette.routing import Mount
    from starlette.staticfiles import StaticFiles

    from server.delivery import Delivery

    return TestClient(Delivery(Starlette(routes=[Mount("/", StaticFiles(directory=ROOT / "web"))])))


def test_text_is_gzipped_and_media_is_not(client):
    r = client.get("/", headers={"accept-encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip"
    files = web_files()
    for path in ("/shop/vendor/gsap-3.15.1.js", "/shop/vendor/rough-notation-0.5.1.js", "/shop/shop.css", "/shop/story.js", "/shop/art.js",
                 "/shop/home.css", "/shop/home.js", "/shop/call.js", "/shop/standin/S-00/voice.json"):
        assert files.get(path, headers={"accept-encoding": "gzip"}).headers.get("content-encoding") == "gzip", path
    for path in ("/shop/fonts/rubik-latin.woff2", "/shop/art/car-leaving-8.webp", "/shop/photo/hbz-portrait-360.avif", "/shop/standin/S-00/voice.mp3"):
        r = files.get(path, headers={"accept-encoding": "gzip"})
        assert r.status_code == 200 and "content-encoding" not in r.headers, path


def test_fonts_and_pictures_are_cached_pages_keep_their_own_rule(client):
    files = web_files()
    assert files.get("/shop/fonts/rubik-arabic.woff2").headers["cache-control"] == "public, max-age=86400"
    assert files.get("/shop/art/festival-night-640.webp").headers["cache-control"] == "public, max-age=86400"
    assert files.get("/shop/photo/hbz-portrait-720.webp").headers["cache-control"] == "public, max-age=86400"
    assert files.get("/shop/shop.css").headers["cache-control"] == "public, max-age=300"
    assert client.get("/s/000").headers["cache-control"] == "no-store"


def test_the_vendored_libraries_have_their_licences_and_recipe():
    """GSAP (ScrollTrigger, SplitText, DrawSVG) and Rough Notation, self-hosted, unmodified, each with its licence."""
    vendor = ROOT / "web" / "shop" / "vendor"
    assert "https://gsap.com/standard-license" in (vendor / "LICENSE-gsap.md").read_text(encoding="utf-8")
    assert "MIT License" in (vendor / "LICENSE-rough-notation.md").read_text(encoding="utf-8")
    readme = (vendor / "README.md").read_text(encoding="utf-8")
    assert "gsap@3.15.1" in readme and "rough-notation@0.5.1" in readme
    bundle = (vendor / "gsap-3.15.1.js").read_text(encoding="utf-8")
    for part in ("GSAP 3.15.1", "ScrollTrigger 3.15.1", "SplitText 3.15.1", "DrawSVGPlugin 3.15.1"):
        assert part in bundle, part
    assert bundle.count("Subject to the terms at https://gsap.com/standard-license.") == 4
    assert (vendor / "rough-notation-0.5.1.js").read_text(encoding="utf-8").startswith("var RoughNotation=")
    assert not list(vendor.glob("motion-*")), "one animation library, not two"


def test_the_brand_can_be_swapped_in_one_folder():
    """The mark is one file, and the colours and the display face are tokens in one file beside it."""
    brand = ROOT / "web" / "shop" / "brand"
    svg = (brand / "mark.svg").read_text(encoding="utf-8")
    for part in ("m-date-l", "m-date-r", "m-thread", "m-knot", "m-words"):
        assert part in svg
    tokens = (brand / "brand.css").read_text(encoding="utf-8")
    assert "--accent:" in tokens and "--font-display:" in tokens and "--frame:" in tokens
    for name in ("shop.css", "base.css", "call.css", "home.css"):
        css = (ROOT / "web" / "shop" / name).read_text(encoding="utf-8")
        assert not re.search(r"#486e4e|#3d5f43", css, re.I), f"the accent is named only in brand.css, not in {name}"


BRIEF_QUOTE = (
    "We look forward to the stations making the region's destinations more accessible and enabling more visitors to "
    "discover all that Al Dhafra has to offer. In doing so, they will support tourism and economic activity, "
    "strengthen local businesses, and create new business and employment opportunities for the people of the region."
)
# The official Arabic, as the Abu Dhabi Media Office and WAM published it on 27 November 2026.
OFFICIAL_AR = (
    "ونتطلع إلى أن تسهم المحطتان في تعريف المزيد من الزوار بما تزخر به المنطقة من إرث تاريخي وثقافي ومقومات طبيعية "
    "وسياحية فريدة، بما يسهم في تنشيط السياحة ودعم المشاريع المحلية وخلق فرص عمل جديدة لأبناء المنطقة."
)


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_leaders_words_are_verbatim_credited_and_sourced(client, lang):
    """The words are cut only at the start (an ellipsis) and run to the end of the published sentence, never altered:
    English from WAM, Arabic the official Arabic release. The key phrase is underlined. The real occasion stands
    with them, so nobody can read them as being about Silah."""
    lead = section(client.get(f"/?lang={lang}").text, "leader")
    quote = unescape(re.sub(r"<[^>]+>", "", re.search(r"<blockquote.*?</blockquote>", lead, re.S).group(0)))
    opens, closes = ("«…", "»") if lang == "ar" else ("“…", "”")
    assert quote.startswith(opens) and quote.endswith(closes)
    assert (OFFICIAL_AR if lang == "ar" else BRIEF_QUOTE).endswith(quote[len(opens):-len(closes)])
    emph = "ودعم المشاريع المحلية" if lang == "ar" else "strengthen local businesses"
    assert f"<em>{emph}</em>" in lead
    source = home.words()["sources"]["leader_ar" if lang == "ar" else "leader"]
    assert f'href="{source}"' in lead and f'cite="{source}"' in lead
    assert ("افتتاح محطتي قطارات الاتحاد في ليوا ومدينة زايد، 27 نوفمبر 2026" if lang == "ar" else
            "Opening Etihad Rail's Liwa and Madinat Zayed stations, 27 November 2026") in seen("<body" + lead)


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_leaders_photo_is_the_official_portrait_whole_credited_never_beside_the_product(client, lang):
    """Amir authorised WAM's official portrait on 10 Dec 2026. It is shown whole (resized only), credited, its
    source in the drawer, with no words, mark or product over it or beside it as if he endorsed Silah."""
    from PIL import Image

    lead = section(client.get(f"/?lang={lang}").text, "leader")
    assert lead.count("<img") == 1 and "/shop/photo/hbz-portrait-" in lead
    with Image.open(ROOT / "web/shop/photo/hbz-portrait-360.webp") as whole:
        assert f'width="{whole.width}" height="{whole.height}"' in lead  # its own proportions: nothing cropped
        assert abs(whole.width / whole.height - 720 / 1129) < 0.002  # and the file is the whole frame
    css = (ROOT / "web/shop/home.css").read_text(encoding="utf-8")
    assert re.search(r"\.lead img\{width:104px;height:auto\}", css) and "object-fit" not in " ".join(re.findall(r"\.lead[^{]*\{[^}]*\}", css))
    assert ("الصورة: وام" if lang == "ar" else "Photo: WAM") in lead
    assert f'href="{home.words()["sources"]["photo"]}"' in lead
    for never in ("mark-svg", "m-date", "/s/000", "button", "sticker"):
        assert never not in lead, never
    assert ("لا تتبناه أي جهة حكومية" if lang == "ar" else "no government body endorses it") in lead
    for size in ("360", "720"):
        for ext in ("webp", "avif"):
            assert (ROOT / "web" / "shop" / "photo" / f"hbz-portrait-{size}.{ext}").stat().st_size < 80_000


@pytest.mark.parametrize("path", ["/", "/?lang=ar", "/sellers", "/sellers?lang=ar"])
def test_no_page_claims_a_programme_a_partner_or_a_carrier(client, path):
    """The three programmes' stamps left the home page on 23 Dec 2026. Silah serves a goal; it never joins one."""
    text = seen(client.get(path).text)
    for never in ("in partnership", "part of the programme", "My Family Innovates", "Strategy 2030",
                  "Entrepreneurs from Emirati", "endorsed by", "Aramex", "DHL", "FedEx", "UPS"):
        assert never.lower() not in text.lower(), never


@pytest.mark.parametrize("path", ["/", "/?lang=ar"])
def test_no_banned_generic_pattern_comes_back(client, path):
    """docs/DESIGN-DOCTRINE.md section 7: no small uppercase eyebrow labels, no boxed quote with a "Source:" line,
    no "Goal:" / "How Silah serves it:" run-in labels, no underlined Source link per card. Sources are numbered
    marks beside what they support and one drawer at the foot."""
    text = client.get(path).text
    for never in ('class="kicker', "quote-card", "q-kicker", "g-label", "why-goals", "source-link", ">Source<", ">المصدر<"):
        assert never not in text, never
    assert text.count('data-test="sources"') == 1
    for name in ("shop.css", "home.css", "base.css"):
        css = (ROOT / "web" / "shop" / name).read_text(encoding="utf-8")
        assert "quote-card" not in css and not re.search(r"border-inline-start: ?\d+px solid", css), name
    assert "text-transform" not in css
