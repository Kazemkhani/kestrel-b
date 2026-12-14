"""Silah server (FastAPI). Serves the site and a handful of routes.

Routes: GET /healthz; /version.json (a local placeholder until the deploy
writes dist/site/version.json); /s/<n>, the one-page shop for sticker n;
/o/<n>?p=<product>, the tap; /ship-quote, shipping test prices; / and /sellers, the story pages. Sticker 000 is the stand-in seller S-00 and its
tap shows the demo-order page, never WhatsApp. Static files come from
dist/site/ when it exists, else web/. WP-14 adds the event logger.
Run with: OFFLINE=1 uv run uvicorn server.app:app --port 8080
"""

from __future__ import annotations

import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

import shipping
from server import catalogue, home, order, ratelimit, registry, shop, visitor
from server.delivery import Delivery

ROOT = Path(__file__).resolve().parent.parent
DIST_SITE = ROOT / "dist" / "site"
WEB = ROOT / "web"
DATA = ROOT / "data"


def static_root() -> Path:
    """dist/site/ when it exists, else web/. SILAH_SITE=web forces web/ (tests, editing pages)."""
    if os.environ.get("SILAH_SITE") == "web":
        return WEB
    return DIST_SITE if DIST_SITE.is_dir() else WEB


def bundle_is_fixture() -> bool:
    """True unless data/meta.json exists and says fixture false."""
    try:
        meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return meta.get("fixture") is not False


@asynccontextmanager
async def lifespan(_app: FastAPI):
    visitor.check_startup()  # fails closed: no signing key, no start (unless OFFLINE=1)
    yield


app = FastAPI(title="Silah", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.add_middleware(Delivery)  # gzip for text, a day's cache for fonts and pictures (server/delivery.py)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def home_page(lang: str | None = None) -> HTMLResponse:
    """The story (web/shop/home.html): the tie, the pain, the product shown, where the AI is, why it matters, and
    one call to action. English or Arabic (?lang=ar), with the stand-in band while the bundle is a fixture."""
    return HTMLResponse(home.render_home(bundle_is_fixture(), lang))


@app.get("/sellers", response_class=HTMLResponse)
def sellers_page(lang: str | None = None) -> HTMLResponse:
    """For sellers (web/shop/sellers.html): three steps, the terms, and the demo shop. English or Arabic."""
    return HTMLResponse(home.render_sellers(bundle_is_fixture(), lang))


STICKERS = {f"{n:03d}" for n in range(0, 61)} | {f"{n:03d}" for n in range(90, 100)}
NO_STORE = {"Cache-Control": "no-store"}


def page(html: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(html, status_code=status, headers=NO_STORE)


@app.get("/version.json")
def version() -> JSONResponse:
    built = static_root() / "version.json"
    if built.is_file():
        return JSONResponse(json.loads(built.read_text(encoding="utf-8")))
    return JSONResponse({"commit": None, "built_at": None, "note": "local placeholder; the deploy writes the real one"})


def resolve(n: str) -> tuple[str, dict | None, bool]:
    """Sticker number to (state, seller catalogue, fixture flag).

    state is one of: standin, open, closed, unbound, missing.
    """
    if n == "000":
        return "standin", catalogue.standin_seller(), True
    code = registry.seller_code_for(n)
    if code is None:
        return "unbound", None, bundle_is_fixture()
    if registry.status_for(code) == "closed":
        return "closed", None, bundle_is_fixture()
    seller = catalogue.seller(code)
    if seller is None:
        return "missing", None, bundle_is_fixture()
    if seller.get("status") == "closed":
        return "closed", None, bundle_is_fixture()
    return "open", seller, seller.get("fixture") is not False


def with_visitor_cookie(response: HTMLResponse, request: Request) -> HTMLResponse:
    """Give the browser a signed visitor id if it has none (see server/visitor.py)."""
    if visitor.verify(request.cookies.get(visitor.COOKIE)) is None:
        https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
        response.set_cookie(
            visitor.COOKIE,
            visitor.issue(),
            max_age=visitor.MAX_AGE_SECONDS,
            httponly=True,
            samesite="lax",
            secure=https,
        )
    return response


@app.get("/s/{n}", response_class=HTMLResponse)
def shop_page(request: Request, n: str, lang: str | None = None) -> HTMLResponse:
    return with_visitor_cookie(_shop_page(n, lang), request)


def _shop_page(n: str, lang: str | None) -> HTMLResponse:
    if n not in STICKERS:
        return page(shop.render_notice("not_found", bundle_is_fixture()), 404)
    try:
        state, seller, fixture = resolve(n)
    except registry.RegistryUnavailable:
        return page(shop.render_notice("sorry", bundle_is_fixture()), 503)
    if state == "unbound":
        return page(shop.render_notice("not_in_use", fixture))
    if state == "closed":
        return page(shop.render_notice("closed", fixture))
    if state == "missing":
        return page(shop.render_notice("sorry", fixture), 503)
    return page(shop.render_shop(seller, n, shop.pick_lang(lang), fixture))


def is_prefetch(request: Request) -> bool:
    """True when the browser fetched the page ahead of a click (Sec-Purpose or Purpose: prefetch, prerender)."""
    purpose = (request.headers.get("sec-purpose") or request.headers.get("purpose") or "").lower()
    return "prefetch" in purpose or "prerender" in purpose


@app.get("/o/{n}", response_class=HTMLResponse)
def tap(request: Request, n: str, p: str | None = None, lang: str | None = None) -> HTMLResponse:
    if n not in STICKERS:
        return page(shop.render_notice("not_found", bundle_is_fixture()), 404)
    vid = visitor.verify_aged(request.cookies.get(visitor.COOKIE))  # a new cookie taps as unsigned
    if n != "000":
        # WP-13 unit 3 switches on the wa.me redirect for real stickers.
        return page(shop.render_notice("sorry", bundle_is_fixture()), 503)
    seller = catalogue.standin_seller()
    product = next((x for x in seller["products"] if x["product_id"] == p), None)
    if product is None:
        return page(shop.render_notice("unknown_product", True), 404)
    # Count first. Over a limit the tap is shown but not counted (no event), and its
    # code is never stored. A limit never stops the page. A browser's prefetch or
    # prerender is not a person pressing Order: it is shown and never counted.
    counted = not is_prefetch(request) and ratelimit.count_tap(n, vid)
    try:
        code = order.make_order_code(seller["seller_code"], store=counted)
    except Exception:  # the order text is shown even without a code; never an error page
        code = None
    if counted:
        order.on_tap(sticker=n, seller_code=seller["seller_code"], product_id=product["product_id"], order_code=code)
    message = order.message_ar(
        market=seller["market"]["name_ar"],
        product=shop.product_name(product, "ar"),
        unit=(product.get("unit_label") or {}).get("ar", ""),
        code=code,
    )
    gloss = order.gloss_en(
        market=seller["market"]["name_en"],
        product=shop.product_name(product, "en"),
        unit=(product.get("unit_label") or {}).get("en", ""),
        code=code,
    )
    return page(shop.render_demo_order(n, shop.pick_lang(lang), message, gloss, code))


@app.get("/ship-quote", response_class=HTMLResponse)
async def ship_quote(
    town: str | None = None,
    city: str | None = None,
    kg: str | None = None,
    lang: str | None = None,
    go: str | None = None,
) -> HTMLResponse:
    """Shipping test prices from four carriers' sandboxes, English or Arabic, once the visitor presses the
    button (go=1); a link without go only fills in the form (see shipping/README.md)."""
    html, status = await shipping.respond(town, city, kg, bundle_is_fixture(), lang, go)
    return page(html, status)


MEDIA_NAME = re.compile(r"^(voice\.(mp3|m4a|wav|ogg|webm|aac)|p[1-6]\.jpg)$")
MEDIA_TYPES = {"mp3": "audio/mpeg", "m4a": "audio/mp4", "wav": "audio/wav", "ogg": "audio/ogg", "webm": "audio/webm", "aac": "audio/aac", "jpg": "image/jpeg"}


@app.get("/m/{code}/{name}")
def media(code: str, name: str) -> Response:
    """A live seller's approved media (docs/CONTRACT.md section 3): served only while the
    registry and her entry both say open (the shop page's own gate) and her entry names
    the file; her voice note only if voice_playable is true. Fails closed: 404 when the
    registry cannot be read. A short private cache, so closing her shop takes effect soon."""
    if not catalogue.SELLER_CODE.match(code) or not MEDIA_NAME.match(name):
        return Response(status_code=404)
    try:
        if registry.status_for(code) != "open":
            return Response(status_code=404)
    except registry.RegistryUnavailable:
        return Response(status_code=404)
    seller = catalogue.seller(code)
    if not seller or seller.get("status") != "open":
        return Response(status_code=404)
    path = f"m/{code}/{name}"
    named = {p.get("photo") for p in seller.get("products", [])}
    if seller.get("voice_playable") is True:
        named.add(seller.get("voice_note"))
    if path not in named:
        return Response(status_code=404)
    body = catalogue.media(code, name)
    if body is None:
        return Response(status_code=404)
    return Response(body, media_type=MEDIA_TYPES[name.rsplit(".", 1)[1]], headers={"Cache-Control": "private, max-age=300"})


app.mount("/", StaticFiles(directory=static_root(), html=False, check_dir=False), name="site")
