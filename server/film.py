"""The film at the top of the home page: the first thing a visitor sees, in English and Arabic.

Its own block, words and files (web/shop/film.css draws it, web/shop/film.js plays it), so the story below can
change without touching it. The two cuts live in web/shop/film/: landscape for laptops and phones held sideways,
portrait for phones held upright. The video carries preload="none": no byte of it travels until the page has
loaded and the frame is in view; with reduced motion it never starts by itself.
"""

from __future__ import annotations

import re
from functools import lru_cache
from html import escape

from server import brand

WIDE = "/shop/film/silah-film-16x9.mp4"
TALL = "/shop/film/silah-film-9x16.mp4"
POSTER_WIDE = ("/shop/film/silah-poster-800.webp", "/shop/film/silah-poster-1280.webp")
POSTER_TALL = "/shop/film/silah-poster-tall-540.webp"
TALL_WHEN = "(max-width: 699px) and (orientation: portrait)"

WORDS = {
    "en": {
        "play": "Play with sound",
        "again": "Start again",
        "length": "Silah in 75 seconds",
        "video": "The Silah film, 75 seconds, with sound and captions",
        "alt": "A still from the Silah film: on a clay road at sunset, a small car drives away from the festival.",
    },
    "ar": {
        "play": "شاهِد مع الصوت",
        "again": "من البداية",
        "length": "صِلة في 75 ثانية",
        "video": "فيلم صِلة، 75 ثانية، مع الصوت والترجمة",
        "alt": "لقطة من فيلم صِلة: سيارة صغيرة تبتعد عن المهرجان على طريق من الطين عند الغروب.",
    },
}

PLAY_ICON = (
    '<svg class="film-tri" viewBox="0 0 24 24"><path fill="currentColor" '
    'd="M6 3.5v17a1 1 0 0 0 1.5.9l14-8.5a1 1 0 0 0 0-1.8l-14-8.5A1 1 0 0 0 6 3.5Z"/></svg>'
)
AGAIN_ICON = (
    '<svg class="film-again" viewBox="0 0 24 24"><path fill="none" stroke="currentColor" stroke-width="2.6" '
    'stroke-linecap="round" stroke-linejoin="round" d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4.5h4.5"/></svg>'
)


@lru_cache(maxsize=None)
def dates_mark() -> str:
    """The mark's two dates, thread and knot, cut from mark.svg itself (never redrawn), without the words."""
    svg = brand.mark_svg()
    body = svg[svg.index(">") + 1 : svg.index('<g class="m-words"')]
    body = re.sub(r"<title>.*?</title>", "", body)
    return f'<svg class="film-mark" viewBox="-13.3 -4.3 10.2 8.7" aria-hidden="true" focusable="false">{body}</svg>'


def block(lang: str) -> str:
    w = WORDS["ar" if lang == "ar" else "en"]
    small, large = POSTER_WIDE
    return (
        '<section class="film" id="film" data-test="film" aria-labelledby="film-title">'
        f'<div class="film-frame" data-film data-wide="{WIDE}" data-tall="{TALL}" data-tall-when="{TALL_WHEN}">'
        '<div class="film-screen">'
        '<picture class="film-poster">'
        f'<source media="{TALL_WHEN}" srcset="{POSTER_TALL}" width="540" height="960">'
        f'<img src="{large}" srcset="{small} 800w, {large} 1280w" '
        'sizes="(min-width: 1360px) 1300px, calc(100vw - 32px)" width="1280" height="720" '
        f'alt="{escape(w["alt"])}" fetchpriority="high" decoding="async">'
        "</picture>"
        f'<video class="film-video" src="{WIDE}" preload="none" muted playsinline loop disablepictureinpicture '
        f'tabindex="-1" aria-label="{escape(w["video"])}"></video>'
        '<span class="film-progress" data-film-progress aria-hidden="true"></span>'
        "</div>"
        '<div class="film-foot">'
        '<button type="button" class="film-play" data-film-play data-test="film-play" aria-describedby="film-length">'
        '<span class="film-disc" aria-hidden="true"><span class="film-ring"></span><span class="film-ring"></span>'
        f"{PLAY_ICON}{AGAIN_ICON}</span>"
        '<span class="film-words" id="film-title">'
        f'<b class="film-cta">{escape(w["play"])}</b><b class="film-cta-again">{escape(w["again"])}</b>'
        f'<small id="film-length">{escape(w["length"])}</small>'
        "</span></button>"
        f"{dates_mark()}"
        "</div></div></section>"
    )
