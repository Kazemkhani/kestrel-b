"""The film opens the home page in English and Arabic: it is the first thing in <main>, it never loads before it
is wanted, and the server sends both cuts as video/mp4 with range requests (206), uncompressed, so a phone can
seek and stream it."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import film, registry
from server.app import WEB, app

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_SITE", "web")
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(ROOT / "tests" / "fixtures" / "registry.test.json"))
    registry.clear_cache()
    yield TestClient(app)
    registry.clear_cache()


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_film_is_the_first_thing_on_the_home_page(client, lang):
    t = client.get(f"/?lang={lang}").text
    main = t[t.index('<main data-test="home">'):]
    first = re.search(r"<section[^>]*>", main).group(0)
    assert 'data-test="film"' in first, first
    block = main[: main.index("</section>")]
    video = re.search(r"<video[^>]*>", block).group(0)
    for need in ('preload="none"', "muted", "playsinline", f'src="{film.WIDE}"'):
        assert need in video, need
    assert "autoplay" not in video  # film.js starts it after load, and never with reduced motion
    assert f'data-tall="{film.TALL}"' in block and 'data-test="film-play"' in block
    assert film.WORDS[lang]["play"] in block and film.WORDS[lang]["length"] in block
    assert re.search(r'<img[^>]+alt="[^"]{20,}"', block), "the poster says what it shows"
    assert 'href="/shop/film.css"' in t and 'src="/shop/film.js"' in t
    assert block.index('data-test="film"') < t.index('data-test="ch-hero"') - t.index('<main data-test="home">')
    for rel in re.findall(r'(?:src|srcset)="(/shop/film/[^" ]+)', block):
        assert (WEB / rel.lstrip("/")).is_file(), rel


@pytest.mark.parametrize("path", [film.WIDE, film.TALL])
def test_both_cuts_are_served_as_video_with_range_requests(client, path):
    size = (WEB / path.lstrip("/")).stat().st_size
    assert size <= 12 * 1024 * 1024, f"{path}: {size} bytes"
    head = client.head(path, headers={"Accept-Encoding": "gzip"})
    assert head.status_code == 200 and head.headers["content-type"] == "video/mp4"
    part = client.get(path, headers={"Range": "bytes=0-1023", "Accept-Encoding": "gzip"})
    assert part.status_code == 206
    assert part.headers["content-type"] == "video/mp4"
    assert part.headers["content-range"] == f"bytes 0-1023/{size}"
    assert "content-encoding" not in part.headers  # never gzipped: the range must be the file's own bytes
    assert part.headers["cache-control"] == "public, max-age=86400"
    assert len(part.content) == 1024 and part.content[4:8] == b"ftyp"
