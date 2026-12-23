"""The story pages (/ and /sellers) and the shared brand: what each screen must say and link to, in English
and Arabic; one footer line and the sources drawer; numbers with their sources; the AI named where it is;
and the delivery rules (gzip for text, a day's cache for fonts and pictures)."""

import gzip
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import home, registry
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


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_story_has_its_six_chapters_in_order(client, lang):
    r = client.get(f"/?lang={lang}")
    assert r.status_code == 200
    order = [r.text.index(f'data-test="ch-{name}"') for name in ("hero", "pain", "how", "ai", "why", "end")]
    assert order == sorted(order)
    assert f'<html lang="{lang}" dir="{"rtl" if lang == "ar" else "ltr"}">' in r.text


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_one_call_to_action_her_shop_and_sellers_second(client, lang):
    text = re.sub(r"\s+", " ", client.get(f"/?lang={lang}").text)
    assert f'href="/s/000?lang={lang}" data-test="home-shop"' in text
    assert f'href="/s/000?lang={lang}" data-test="home-shop-end"' in text
    assert f'href="/sellers?lang={lang}" data-test="home-sellers"' in text
    words = home.words()[lang]
    assert words["cta"] in text and words["cta_sellers"] in text


def test_the_home_page_says_where_the_ai_is_and_that_silah_only_connects(client):
    r = client.get("/")
    assert "AI turns her voice note into a shop in seven languages." in r.text
    assert "Every price is checked against her own words." in r.text
    # On a call the agent itself writes her words down, so "the AI never makes up a price" is not ours to say.
    assert "never makes up a price" not in r.text and "she hears every price and says yes first" in r.text
    assert "Silah connects buyer and seller. It never takes payment." in r.text
    assert "Nowhere else" not in r.text  # the calls, the machine voices and the pictures are AI too
    assert "speaks on Silah&#x27;s calls" in r.text or "speaks on Silah's calls" in r.text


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


def test_the_sellers_page_says_how_a_voice_note_reaches_us_and_that_we_can_call(client):
    en, ar = client.get("/sellers").text, client.get("/sellers?lang=ar").text
    assert "A member of our team records it with you." in en and "Send one voice note" not in en
    assert "No WhatsApp? Silah calls you with each order instead (in testing)." in en
    assert "ليس لديك واتساب؟" in ar and "قيد الاختبار" in ar


def test_maans_words_are_really_on_the_linked_page():
    """The sentence as the Abu Dhabi Media Office published it, opened again on 23 Dec 2026. The stamp and every
    quoted part of the goal must stand in it, not only in our own copy."""
    published = ("more competitive, sustainable and market-ready businesses",
                 "branding and digital marketing, artificial intelligence (AI) tools and market readiness")
    maan = home.words()["goals"][0]
    assert any(maan["stamp"] in p for p in published)
    for quoted in re.findall("“([^”]+)”", maan["goal"]):
        assert any(quoted in p for p in published), quoted


def test_the_visitor_number_carries_its_source_beside_it_and_in_the_panel(client):
    r = client.get("/")
    sources = home.words()["sources"]
    assert "700,000+" in r.text and "in 23 days" in r.text
    assert r.text.count(f'href="{sources["visitors"]}"') == 2  # beside the number, and in the Sources drawer
    for key in ("liwa", "dhafra", "dates", "dalma", "yasat"):
        assert f'href="{sources[key]}"' in r.text


@pytest.mark.parametrize("path", ["/", "/?lang=ar", "/sellers", "/sellers?lang=ar"])
def test_no_band_no_notes_one_footer_line_and_the_sources_drawer(client, path):
    """16 Dec 2026, owner's decision: no band, no notes panel; one small footer line. Sources stay, in a drawer."""
    r = client.get(path)
    assert BAND not in r.text
    assert "About this prototype" not in r.text and "عن هذا النموذج التجريبي" not in r.text
    assert r.text.count('data-test="foot"') == 1
    assert r.text.count('data-test="sources"') == 1
    seen = re.sub(r"<[^>]+>", " ", r.text)
    for gone in ("stand-in", "Stand-in", "demo", "S-00", "تجريبي"):
        assert gone not in seen, gone


def test_the_story_shows_the_products_real_output(client):
    """The order message and the seven-language shop come from the product's own code."""
    r = client.get("/")
    assert "السلام عليكم" in r.text and home.EXAMPLE_CODE in r.text
    assert r.text.count('class="mini-shop') == 7 and r.text.count("data-lang-chip") == 7
    assert "35 AED" in r.text and "35 درهم" in r.text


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
    assert '/shop/brand/brand.css' in r.text and ('/shop/shop.css' in r.text or '/shop/base.css' in r.text)
    assert "prefers-reduced-motion" in r.text or "/shop/base.css" in r.text  # the motion switch respects reduced motion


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
    for path in ("/shop/vendor/gsap-3.15.1.js", "/shop/vendor/rough-notation-0.5.1.js", "/shop/shop.css", "/shop/story.js", "/shop/art.js"):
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
    shop_css = (ROOT / "web" / "shop" / "shop.css").read_text(encoding="utf-8")
    assert not re.search(r"#486e4e|#3d5f43", shop_css, re.I), "the accent is named only in brand.css"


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


def leader_section(text: str) -> str:
    return re.search(r'<section class="field teal leader"[^>]*data-test="leader"[^>]*>(.*?)</section>', text, re.S).group(1)


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_leaders_words_are_verbatim_credited_and_sourced(client, lang):
    """The words are cut only at the start (an ellipsis), never altered: English from WAM, Arabic the official
    Arabic release. The key phrase is the one the hand-drawn mark underlines."""
    from html import unescape

    section = leader_section(client.get(f"/?lang={lang}").text)
    quote = unescape(re.sub(r"<[^>]+>", "", re.search(r"<blockquote.*?</blockquote>", section, re.S).group(0)))
    words = quote.strip().removeprefix("“…").removesuffix("”")
    assert words in (OFFICIAL_AR if lang == "ar" else BRIEF_QUOTE)
    assert len(words) > 120  # the meaning is kept, not a fragment
    emph = "ودعم المشاريع المحلية" if lang == "ar" else "strengthen local businesses"
    assert f'<em class="key-phrase" data-mark>{emph}</em>' in section
    source = home.words()["sources"]["leader_ar" if lang == "ar" else "leader"]
    assert f'href="{source}"' in section and f'cite="{source}"' in section
    assert "27" in section and "2026" in section


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_leaders_photo_is_the_official_portrait_whole_credited_never_beside_the_product(client, lang):
    """Amir authorised WAM's official portrait on 10 Dec 2026. It is shown whole (resized only), credited, its
    source in the drawer, with no words, mark or product over it or beside it as if he endorsed Silah."""
    section = leader_section(client.get(f"/?lang={lang}").text)
    assert section.count("<img") == 1 and "/shop/photo/hbz-portrait-" in section
    assert 'width="720" height="1129"' in section  # the whole frame's own proportions: nothing cropped
    assert ("الصورة: وام" if lang == "ar" else "Photo: WAM") in section
    assert f'href="{home.words()["sources"]["photo"]}"' in section
    for never in ("mark-svg", "m-date", "/s/000", "button", "sticker"):
        assert never not in section, never
    assert ("لا تتبناه أي جهة حكومية" if lang == "ar" else "no government body endorses it") in section
    for size in ("360", "720"):
        for ext in ("webp", "avif"):
            assert (ROOT / "web" / "shop" / "photo" / f"hbz-portrait-{size}.{ext}").stat().st_size < 80_000


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_three_programmes_are_stamps_served_never_joined(client, lang):
    r = client.get(f"/?lang={lang}")
    block = re.search(r'data-test="goals"[^>]*>(.*?)</section>', r.text, re.S).group(1)
    assert block.count('<li class="stamp') == 3
    sources = home.words()["sources"]
    for key in ("maan", "families", "tourism"):
        assert sources[key] in block
    for g in home.words()["goals"]:
        assert g["stamp"] in g["goal"]  # the words on a stamp are the programme's own, verbatim
        assert f"“{g['stamp']}”" in block.replace("&#x27;", "'")
    assert "“1,000 entrepreneurs from Emirati families”" in block
    for never in ("part of the", "endorsed", "delivering", "in partnership"):
        assert never not in block.lower().replace("not part of these programmes", "")


@pytest.mark.parametrize("path", ["/", "/?lang=ar"])
def test_no_banned_generic_pattern_comes_back(client, path):
    """docs/DESIGN-DOCTRINE.md section 7: no small uppercase eyebrow labels, no boxed quote with a "Source:" line,
    no "Goal:" / "How Silah serves it:" run-in labels, no underlined Source link per card. Sources are numbered
    marks beside what they support and one drawer at the foot."""
    text = client.get(path).text
    for never in ('class="kicker', "quote-card", "q-kicker", "g-label", "why-goals", "source-link", ">Source<", ">المصدر<"):
        assert never not in text, never
    assert text.count('data-test="sources"') == 1
    css = (ROOT / "web" / "shop" / "shop.css").read_text(encoding="utf-8")
    assert "quote-card" not in css and "border-inline-start: 4px" not in css


def test_the_pain_lines_carry_their_sources(client):
    r = client.get("/")
    sources = home.words()["sources"]
    assert "Al Dhafra&#x27;s hotels hosted 147,900 guests in all of 2025." in r.text or "Al Dhafra's hotels hosted 147,900 guests in all of 2025." in r.text
    assert "Winning a new customer costs five to 25 times more than keeping one." in r.text
    assert f'href="{sources["hotels"]}"' in r.text and f'href="{sources["keep"]}"' in r.text
