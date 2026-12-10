"""The Silah brand as the pages use it: the mark, the shared header and the "About this prototype" panel.

The mark is drawn once, in web/shop/brand/mark.svg (two clay dates tied at their tips by one thread with a
small knot, beside صِلة and SILAH, traced from the sticker's own code in field-kit STICKER/sticker_v2.py (sticker_v3.py now draws the sticker from this file), the
words shaped from Noto Sans Arabic 700 and Noto Sans 600 into paths, so they are never retyped). The colour
tokens and the display face live beside it in web/shop/brand/brand.css. Swapping the brand means replacing
that folder; nothing here names a colour.
"""

from __future__ import annotations

from functools import lru_cache
from html import escape
from pathlib import Path

BRAND = Path(__file__).resolve().parent.parent / "web" / "shop" / "brand"

# Every page links the brand tokens first, then the page styles, then says whether things may move: the
# "motion" class is set before the first paint unless the visitor asked for reduced motion, and taken away
# again after three seconds if the story script never arrived (so nothing waits hidden for a script).
MOTION_SWITCH = (
    "<script>(function(d){if(!matchMedia('(prefers-reduced-motion: reduce)').matches){d.classList.add('motion');"
    "setTimeout(function(){if(d.querySelector('.rv')&&!d.hasAttribute('data-story'))d.classList.remove('motion')},3000)}})"
    "(document.documentElement)</script>"
)
STYLES = (
    '<link rel="preload" href="/shop/fonts/rubik-latin.woff2" as="font" type="font/woff2" crossorigin>'
    '<link rel="stylesheet" href="/shop/brand/brand.css"><link rel="stylesheet" href="/shop/shop.css">' + MOTION_SWITCH
)


ARABIC_PRELOAD = (
    '<link rel="preload" href="/shop/fonts/noto-sans-arabic.woff2" as="font" type="font/woff2" crossorigin>'
    '<link rel="preload" href="/shop/fonts/rubik-arabic.woff2" as="font" type="font/woff2" crossorigin>'
)


def styles(direction: str = "ltr") -> str:
    """The head's styles. Right-to-left pages also fetch their Arabic faces at once, so the words do not jump
    when the font arrives (Lighthouse measured the shift on the Arabic shop)."""
    return ARABIC_PRELOAD + STYLES if direction == "rtl" else STYLES


@lru_cache(maxsize=None)
def mark_svg() -> str:
    return (BRAND / "mark.svg").read_text(encoding="utf-8").strip()


def mark(href: str = "/") -> str:
    """The header mark: a link home, named by the mark's own title (صِلة SILAH)."""
    return f'<a class="mark" href="{escape(href)}" data-test="mark">{mark_svg()}</a>'


def hero_mark() -> str:
    """The large mark that ties itself together on the home page (decorative: the header already names it)."""
    svg = mark_svg().replace('role="img"', 'aria-hidden="true"', 1)
    return f'<div class="hero-mark">{svg}</div>'


def header(home_href: str = "/", extra: str = "") -> str:
    """The same top bar on every page: the mark at the start, the page's own links at the end."""
    return f'<header class="bar" data-test="bar">{mark(home_href)}<div class="bar-end">{extra}</div></header>'


def about(heading: str, lines: list[str], lang: str = "en", direction: str = "ltr", drawer: str = "") -> str:
    """One small, calm band at the foot of the page that gathers the honesty notes, instead of paragraphs across
    it; `drawer` (ready HTML) is the page's one Sources drawer, if it has one. `lines` are ready HTML (each
    already escaped by the caller). Never a card: a full-width band in the page's own paper (docs/DESIGN.md)."""
    items = "".join(f"<li>{line}</li>" for line in lines if line)
    return (
        f'<section class="about" id="about" data-test="about" lang="{lang}" dir="{direction}"><div class="about-in">'
        f'<h2 class="about-title">{escape(heading, quote=False)}</h2><ul>{items}</ul>{drawer}</div></section>'
    )
