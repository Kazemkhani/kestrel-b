"""Silah server (FastAPI). Serves the site and a handful of routes.

Routes: GET /healthz; /version.json (a local placeholder until the deploy
writes dist/site/version.json); /s/<n>, the one-page shop for sticker n;
/o/<n>?i=<product>:<count>,... (or ?p=<product>), the tap, which sends the visitor to the seller's own WhatsApp
with the order text and its code; /seller/<token>, the seller's private page,
where she says what happened to each message; /api/live, counts only; /team, to
mark a teammate's phone; /stage, the hall screen, and /api/stage, its feed; /ship-quote, shipping test prices; / and /sellers, the
story pages. Sticker 000 is the stand-in seller S-00 and its tap shows the
order page with a WhatsApp link that holds no number. Scans, language choices, taps and the seller's
answers are written as events (server/events.py, docs/CONTRACT.md section 5).
Static files come from dist/site/ when it exists, else web/.
Run with: OFFLINE=1 uv run uvicorn server.app:app --port 8080
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
from fastapi import FastAPI, Request
from urllib.parse import parse_qs, quote

from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

import shipping
from server import agent_tools, calls, catalogue, demo, events, home, live, order, orders, phone_pages, private_store, ratelimit, registry, seller as seller_page, shop, stage, team, twin, visitor
from server.delivery import Delivery
from server.headers import SecurityHeaders

ROOT = Path(__file__).resolve().parent.parent
DIST_SITE = ROOT / "dist" / "site"
WEB = ROOT / "web"
DATA = ROOT / "data"
log = logging.getLogger("silah.app")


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


# Every page is served by a thread. Cloud Run sends one instance at most 40 requests at once (scripts/deploy.sh), so
# with more threads than that, requests waiting for slow storage can never keep the home page waiting for a thread.
THREADS = 100


def warm() -> None:
    """Before the first visitor: load the storage library, sign in, read the registry. Never stops the start."""
    try:
        registry.reachable()
    except Exception:  # noqa: BLE001 - the first visitor tries again
        pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    visitor.check_startup()  # fails closed: no signing key, no start (unless OFFLINE=1)
    anyio.to_thread.current_default_thread_limiter().total_tokens = THREADS
    if not registry.offline():
        threading.Thread(target=warm, name="silah-warm", daemon=True).start()
    yield
    if left := await run_in_threadpool(events.flush):  # events whose page did not wait for them
        log.warning("%d events were still being stored when the server stopped", left)


class BodyLimit:
    """Refuse a request body over 64 KB before it is held in memory (no page or tool needs more)."""
    MAX = 64 * 1024

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD"):
            return await self.app(scope, receive, send)
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return
            body, more = body + message.get("body", b""), message.get("more_body", False)
            if len(body) > self.MAX:
                return await JSONResponse({"ok": False, "error": "too_large"}, 413)(scope, receive, send)
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)


app = FastAPI(title="Silah", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.add_middleware(BodyLimit)
app.add_middleware(Delivery)  # gzip for text, a day's cache for fonts and pictures (server/delivery.py)
app.add_middleware(SecurityHeaders)  # nosniff, no framing, referrer, HSTS over https (server/headers.py)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/ready")
def ready() -> JSONResponse:
    """For an uptime check: 503 while the private records cannot be read (the pages then use their last good copy)."""
    ok = registry.reachable()
    return JSONResponse({"ok": ok}, 200 if ok else 503, headers=NO_STORE)


@app.get("/", response_class=HTMLResponse)
def home_page(lang: str | None = None) -> HTMLResponse:
    """The home page (web/shop/home.html): a phone call that becomes her shop, played by the sample seller; why it
    matters; where the AI is; and one way in, her shop. English or Arabic (?lang=ar)."""
    return HTMLResponse(home.render_home(bundle_is_fixture(), lang))


@app.get("/twin", response_class=HTMLResponse)
def twin_page(lang: str | None = None) -> HTMLResponse:
    """The digital twin on its own page: one order, seen from her basic phone and her customer's smartphone."""
    return HTMLResponse(twin.render_page(lang))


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


def https(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"


def visitor_for(request: Request) -> tuple[str | None, str | None]:
    """(the visitor id for events, a new cookie value to set or None). A browser without a valid cookie gets
    one now, and this request's events already carry its id, so the first scan joins its later tap."""
    existing = visitor.verify(request.cookies.get(visitor.COOKIE))
    if existing is not None:
        return existing, None
    if not ratelimit.allow_mint(client_address(request)):  # coarse: the page is served without a new id
        return None, None
    value = visitor.issue()
    return (None if visitor.using_development_key() else value.split(".")[0]), value


def origin_hash(request: Request) -> str | None:
    """A keyed, truncated hash of the caller's network address, so limits can tell networks apart
    without storing an address."""
    import hashlib, hmac, os
    address = client_address(request)
    if not address:
        return None
    import ipaddress
    try:  # IPv4 exact (UAE mobile buyers share carrier addresses, so wider blocks would lock them out);
        # IPv6 by /64, one subscriber's allocation, so rotating inside it does not make new buckets
        ip = ipaddress.ip_address(address)
        if ip.version == 6:
            ip = ip.ipv4_mapped or ip.sixtofour or (ip.teredo[1] if ip.teredo else None) or ip
        address = str(ip) if ip.version == 4 else str(ipaddress.ip_network(f"{ip}/64", strict=False))
    except ValueError:
        pass
    key = (os.environ.get("SILAH_VISITOR_KEY") or "dev").encode()
    return hmac.new(key, address.encode(), hashlib.sha256).hexdigest()[:16]


LB_ADDRESS = os.environ.get("SILAH_LB_ADDRESS", "136.82.153.18")


def client_address(request: Request) -> str | None:
    """The caller's address for the coarse cookie limit only. Never stored.

    Cloud Run's front end appends the real client address as the right-most
    X-Forwarded-For entry; anything to its left is sent by the client and can be
    forged, so only the right-most entry is used."""
    hops = [h.strip() for h in (request.headers.get("x-forwarded-for") or "").split(",") if h.strip()]
    if len(hops) > 1 and hops[-1] == LB_ADDRESS:  # through the load balancer: "<client>, <load balancer>"
        return hops[-2]
    return hops[-1] if hops else (request.client.host if request.client else None)


def with_visitor_cookie(response: HTMLResponse, request: Request, value: str | None = None) -> HTMLResponse:
    """Give the browser a signed visitor id if it has none (see server/visitor.py)."""
    if value is None and visitor.verify(request.cookies.get(visitor.COOKIE)) is None:
        if not ratelimit.allow_mint(client_address(request)):
            return response
        value = visitor.issue()
    if value is not None:
        response.set_cookie(
            visitor.COOKIE,
            value,
            max_age=visitor.MAX_AGE_SECONDS,
            httponly=True,
            samesite="lax",
            secure=https(request),
        )
    return response


def is_team(request: Request) -> bool:
    return team.is_team(request.cookies.get(team.COOKIE)) or is_demo(request)


def is_demo(request: Request) -> bool:
    """Our own laptop, where the sample shop makes a real call (server/demo.py)."""
    return demo.ends(request.cookies.get(demo.COOKIE)) is not None


@app.get("/demo/{key}")
def demo_laptop(request: Request, key: str) -> Response:
    """Makes this browser ours until the key runs out, then opens the sample shop."""
    end = demo.ends(key)
    if end is None:
        return HTMLResponse(shop.render_notice("not_found", bundle_is_fixture()), 404, headers=PRIVATE_HEADERS)
    response = RedirectResponse("/s/000", 303, headers=PRIVATE_HEADERS)
    response.set_cookie(demo.COOKIE, key, max_age=max(1, end - int(demo.clock())), httponly=True, samesite="lax",
                        secure=https(request))
    return response


@app.get("/s/{n}", response_class=HTMLResponse)
def shop_page(request: Request, n: str, lang: str | None = None, new: str | None = None) -> HTMLResponse:
    typed = "".join(str(int(c)) for c in n.strip() if c.isdecimal()).zfill(3)
    if n not in STICKERS and typed in STICKERS and n.strip().isdecimal():  # typed by hand: 91, or in Arabic digits
        return RedirectResponse(f"/s/{typed}" + (f"?lang={lang}" if lang in shop.LANGS else ""), 302, headers=NO_STORE)
    orders.purge_if_due()  # a visit is the clock that deletes old buyers' details (server/orders.py)
    vid, new_cookie = visitor_for(request)
    response, seller_code, fixture = _shop_page(n, lang, changed=bool(new))
    if seller_code is not None and not new and not is_prefetch(request):  # new: sent back here by changed(), not a scan
        shown = shop.pick_lang(lang)
        team_device = is_team(request)
        events.record("scan", n, seller_code, lang=shown, visitor=vid, fixture=fixture, team_device=team_device)
        if lang in shop.LANGS:  # the visitor chose a language
            events.record("lang", n, seller_code, lang=lang, visitor=vid, fixture=fixture, team_device=team_device)
    return with_visitor_cookie(response, request, new_cookie)


def _shop_page(n: str, lang: str | None, changed: bool = False) -> tuple[HTMLResponse, str | None, bool]:
    """(page, seller code when a shop was shown, fixture flag)."""
    if n not in STICKERS:
        return page(shop.render_notice("not_found", bundle_is_fixture()), 404), None, True
    try:
        state, seller, fixture = resolve(n)
    except registry.RegistryUnavailable:
        return page(shop.render_notice("sorry", bundle_is_fixture()), 503), None, True
    if state == "unbound":
        return page(shop.render_notice("not_in_use", fixture)), None, fixture
    if state == "closed":
        return page(shop.render_notice("closed", fixture)), None, fixture
    if state == "missing":
        return page(shop.render_notice("sorry", fixture), 503), None, fixture
    return page(shop.render_shop(seller, n, shop.pick_lang(lang), fixture, changed)), seller["seller_code"], fixture


def is_prefetch(request: Request) -> bool:
    """True when nobody is looking: the browser fetched the page ahead of a click (Sec-Purpose or Purpose: prefetch,
    prerender), or a link checker asked for the headers alone (HEAD). Shown, and never counted."""
    if request.method == "HEAD":
        return True
    purpose = (request.headers.get("sec-purpose") or request.headers.get("purpose") or "").lower()
    return "prefetch" in purpose or "prerender" in purpose


def chosen(seller: dict, p: str | None, i: str | None) -> list[tuple[dict, int]] | None:
    """What the tap asks for: ?i= (several products with counts) or ?p= (one of one). None: not on her page."""
    products = seller.get("products", [])
    if i:
        return order.parse_items(i, products)
    return next(([(x, 1)] for x in products if p and x.get("product_id") == p), None)


def changed(n: str, items: list[tuple[dict, int]], k: str | None, lang: str | None) -> Response | None:
    """The buyer's page showed other prices or products than her shop has now (order.mark): back to her shop with the same
    list, the new prices and one line that says so. Nothing is counted, sent or stored. No marks (an old link, or the
    shop without JavaScript, whose message names no price): nothing to compare."""
    if not k or k == order.marks(items):
        return None
    kept = ",".join(f"{product['product_id']}:{count}" for product, count in items)
    return RedirectResponse(shop.address(f"/s/{n}", i=kept, lang=shop.pick_lang(lang), new="1"), 303, headers=NO_STORE)


def same_order(seller: dict, code: str | None, sig: str | None, vid: str | None) -> bool:
    """This server gave this order code to this visitor for this seller (visitor.sign_order): it is the same order
    again, in another language, after a reload or from its form, so it is not a second tap. Any other code is ignored
    and a new one is made: a stranger who chose the code could follow the buyer's order."""
    return bool(code and ORDER_CODE.match(code) and code.startswith(seller["seller_code"].replace("-", "") + "-")
                and visitor.owns_order(sig, code, vid, seller["seller_code"]))


def order_text(seller: dict, items: list[tuple[dict, int]], several: bool, code: str | None) -> str:
    """The Arabic message. ?p= alone keeps its own sentence and template."""
    market = (seller.get("market") or {}).get("name_ar", "")
    if several:
        return order.message_items_ar(market, items, code)
    product = items[0][0]
    return order.message_ar(market=market, product=shop.product_name(product, "ar"),
                            unit=(product.get("unit_label") or {}).get("ar", ""), code=code)


@app.get("/o/{n}", response_class=HTMLResponse)
def tap(request: Request, n: str, p: str | None = None, lang: str | None = None, i: str | None = None,
        c: str | None = None, s: str | None = None, k: str | None = None) -> Response:
    if ORDER_CODE.match(n.upper()):  # the buyer's order page (docs/PHONE-ROUTE.md P2, P4), typed in any case
        return order_status_page(n.upper(), lang)
    if n not in STICKERS:
        return page(shop.render_notice("not_found", bundle_is_fixture()), 404)
    vid = visitor.verify_aged(request.cookies.get(visitor.COOKIE))  # a new cookie taps as unsigned
    if n != "000":
        return real_tap(request, n, p, vid, lang, i, c, s, k)
    seller = catalogue.standin_seller()
    items = chosen(seller, p, i)
    if items is None:
        return page(shop.render_notice("unknown_product", True), 404)
    if (back := changed(n, items, k, lang)) is not None:
        return back
    mine, new_cookie = visitor_for(request)
    if same_order(seller, c, s, mine):
        code = c
    else:
        # Count first. Over a limit the tap is shown but not counted (no event), and its
        # code is never stored. A limit never stops the page. A browser's prefetch or
        # prerender is not a person pressing Order: it is shown and never counted.
        counted = not is_prefetch(request) and ratelimit.count_tap(n, vid)
        try:
            code = order.make_order_code(seller["seller_code"], store=counted)
        except Exception:  # the order text is shown even without a code; never an error page
            code = None
        if counted:  # one event for one order, however many products, so the count of taps stays a count of orders
            order.on_tap(sticker=n, seller_code=seller["seller_code"], product_id=items[0][0]["product_id"],
                         order_code=code, visitor=visitor.verify(request.cookies.get(visitor.COOKIE)), fixture=True,
                         team_device=is_team(request))
    message = order_text(seller, items, bool(i), code)
    keep = {"i": i} if i else {"p": p}
    # Our laptop: a real call, for one product, because Silah reads her one for each order. Anyone else: the call, shown.
    call = "show" if not (is_demo(request) and demo.ready()) else "real" if len(items) == 1 else ""
    html = shop.render_demo_order(seller, n, shop.pick_lang(lang), items, message, order.wa_link("", message), code,
                                  visitor.sign_order(code, mine, seller["seller_code"]), call=call, **keep)
    return with_visitor_cookie(page(html), request, new_cookie)


WHATSAPP_DIGITS = re.compile(r"^[1-9][0-9]{7,14}$")


def real_tap(request: Request, n: str, p: str | None, aged_vid: str | None, lang: str | None = None,
             i: str | None = None, c: str | None = None, s: str | None = None, k: str | None = None) -> Response:
    """A real sticker's tap: count it, write the tap event, and send the visitor to the seller's own WhatsApp
    with the Arabic order text and its code. The number appears only in this redirect (docs/CONTRACT.md 6)."""
    try:
        state, seller, fixture = resolve(n)
        digits = registry.number_for(seller["seller_code"]) if state == "open" else None
    except registry.RegistryUnavailable:
        return page(shop.render_notice("sorry", bundle_is_fixture()), 503)
    if state == "unbound":
        return page(shop.render_notice("not_in_use", fixture))
    if state == "closed":
        return page(shop.render_notice("closed", fixture))
    if state != "open":
        return page(shop.render_notice("sorry", fixture), 503)
    items = chosen(seller, p, i)
    if items is None:
        return page(shop.render_notice("unknown_product", fixture), 404)
    if (back := changed(n, items, k, lang)) is not None:
        return back
    if seller.get("order_via") == "silah_call":  # no WhatsApp: the short form, and Silah calls her
        if len(items) > 1:  # Silah reads her one product for each order: never drop the others in silence
            return page(shop.render_notice("unknown_product", fixture), 404)
        return call_me_tap(request, n, seller, items[0][0], aged_vid, fixture, lang, items[0][1], c, s)
    if not digits or not WHATSAPP_DIGITS.match(str(digits)) or str(digits) == "971000000000":
        return page(shop.render_notice("sorry", fixture), 503)  # no dialable number: never a dead link
    counted = not is_prefetch(request) and ratelimit.count_tap(n, aged_vid)
    try:
        code = order.make_order_code(seller["seller_code"], store=counted)
    except Exception:  # the order text is sent even without a code
        code = None
    if counted:
        order.on_tap(sticker=n, seller_code=seller["seller_code"], product_id=items[0][0]["product_id"], order_code=code,
                     visitor=visitor.verify(request.cookies.get(visitor.COOKIE)), fixture=fixture,
                     team_device=is_team(request))
    message = order_text(seller, items, bool(i), code)
    headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"}
    return RedirectResponse(order.wa_link(str(digits), message), status_code=302, headers=headers)


PRIVATE_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow"}
ORDER_CODE = orders.ORDER_CODE


def seller_for(token: str) -> str | None:
    return registry.seller_for_token(token)


@app.get("/seller/{token}", response_class=HTMLResponse)
def seller_home(token: str, saved: str | None = None) -> HTMLResponse:
    """The seller's private page: her Silah messages and what happened to each. Unknown token: the 404 notice."""
    try:
        code = seller_for(token)
    except registry.RegistryUnavailable:
        return HTMLResponse(shop.render_notice("sorry", bundle_is_fixture()), 503, headers=PRIVATE_HEADERS)
    if code is None:
        return HTMLResponse(shop.render_notice("not_found", bundle_is_fixture()), 404, headers=PRIVATE_HEADERS)
    shown = saved if saved and ORDER_CODE.match(saved) else None
    return HTMLResponse(seller_page.render(token, code, events.all_events(), shown), headers=PRIVATE_HEADERS)


@app.post("/seller/{token}/confirm")
async def seller_confirm(request: Request, token: str) -> Response:
    """One of her three answers for one of her own order codes, written as a confirm event."""
    body = (await request.body())[:2048].decode("utf-8", "replace")
    return await run_in_threadpool(_seller_confirm, token, {k: v[0] for k, v in parse_qs(body).items()})


def _seller_confirm(token: str, form: dict) -> Response:
    try:
        code = seller_for(token)
    except registry.RegistryUnavailable:
        return HTMLResponse(shop.render_notice("sorry", bundle_is_fixture()), 503, headers=PRIVATE_HEADERS)
    if code is None:
        return HTMLResponse(shop.render_notice("not_found", bundle_is_fixture()), 404, headers=PRIVATE_HEADERS)
    answer, order_code = form.get("confirm"), form.get("order_code", "")
    tap = next((r for r in seller_page.enquiries(code, events.all_events()) if r["order_code"] == order_code), None)
    if answer not in seller_page.CONFIRMS or tap is None:
        return HTMLResponse(shop.render_notice("not_found", bundle_is_fixture()), 400, headers=PRIVATE_HEADERS)
    events.record("confirm", tap["sticker"], code, product_id=tap.get("product_id"), order_code=order_code,
                  confirm=answer, fixture=tap["fixture"])
    return RedirectResponse(f"/seller/{token}?saved={quote(order_code)}", status_code=303, headers=PRIVATE_HEADERS)


@app.get("/api/live")
def api_live() -> JSONResponse:
    return JSONResponse(live.snapshot(), headers={"Cache-Control": f"public, max-age={live.CACHE_SECONDS}"})


TEAM_FORM = (
    '<form method="post" action="/team" class="team-form"><label>Presenter code '
    '<input name="code" type="password" autocomplete="off" required></label> '
    '<button type="submit" class="order-button">Mark this phone</button></form>'
)


def team_page(message: str, status: int = 200) -> HTMLResponse:
    html = shop.render_notice("not_found", True).replace(
        f"<h1>{shop.esc(shop.strings('en')['not_found'])}</h1>", f"<h1>{shop.esc(message)}</h1>{TEAM_FORM}", 1
    )
    return HTMLResponse(html, status_code=status, headers=PRIVATE_HEADERS)


@app.get("/team", response_class=HTMLResponse)
def team_get(request: Request) -> HTMLResponse:
    """Mark a teammate's phone, so its scans and taps are left out of every count."""
    if is_team(request):
        return team_page("This phone is marked as a team device. Its events are never counted.")
    return team_page("Mark this phone as a team device: its scans and taps will never be counted.")


@app.post("/team", response_class=HTMLResponse)
async def team_post(request: Request) -> HTMLResponse:
    body = (await request.body())[:512].decode("utf-8", "replace")
    code = (parse_qs(body).get("code") or [""])[0]
    if visitor.using_development_key() or not team.code_ok(code):
        return team_page("That code did not work. Nothing was changed.", 403)
    response = team_page("This phone is marked as a team device. Its events are never counted.")
    response.set_cookie(team.COOKIE, team.cookie_value(), max_age=team.MAX_AGE_SECONDS, httponly=True,
                        samesite="lax", secure=https(request))
    return response


@app.get("/ship-quote", response_class=HTMLResponse)
async def ship_quote(
    town: str | None = None,
    city: str | None = None,
    kg: str | None = None,
    lang: str | None = None,
    go: str | None = None,
) -> HTMLResponse:
    """Shipping test prices from four carriers' sandboxes, English or Arabic, once the visitor presses the
    button (go=1); a link without go only fills in the form (see shipping/README.md). Off on the site: no carrier
    has given us a price, so it answers 404 unless SILAH_SHIP_QUOTE=1 (the tests and a developer's machine)."""
    if os.environ.get("SILAH_SHIP_QUOTE") != "1":
        return page(shop.render_notice("not_found", bundle_is_fixture()), 404)
    html, status = await shipping.respond(town, city, kg, bundle_is_fixture(), lang, go)
    return page(html, status)


MEDIA_NAME = re.compile(r"^(voice\.(mp3|m4a|wav|ogg|webm|aac)|p[1-6]\.jpg)\Z")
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


# ---------- Phone-first Silah (docs/PHONE-ROUTE.md P1 to P5) ----------


def call_me_tap(request: Request, n: str, seller: dict, product: dict, aged_vid: str | None, fixture: bool,
                lang: str | None, quantity: int = 1, c: str | None = None, s: str | None = None) -> HTMLResponse:
    """A tap on a "call me through Silah" shop: counted and written like any tap (a tap is never a sale), then
    the short form. Its order code rides in the form, so the tap and the request share one code."""
    mine, new_cookie = visitor_for(request)
    again = same_order(seller, c, s, mine)
    counted = not again and not is_prefetch(request) and ratelimit.count_tap(n, aged_vid)
    try:
        code = c if again else order.make_order_code(seller["seller_code"], store=counted)
    except Exception:  # the form makes its own code when it is sent
        code = None
    if counted:
        order.on_tap(sticker=n, seller_code=seller["seller_code"], product_id=product["product_id"], order_code=code,
                     visitor=visitor.verify(request.cookies.get(visitor.COOKIE)), fixture=fixture,
                     team_device=is_team(request))
    html = phone_pages.render_form(seller, n, product, quantity, code, shop.pick_lang(lang),
                                   sig=visitor.sign_order(code, mine, seller["seller_code"]))
    return with_visitor_cookie(HTMLResponse(html, headers=PRIVATE_HEADERS), request, new_cookie)


def order_status_page(code: str, lang: str | None) -> HTMLResponse:
    orders.purge_if_due()
    shown = shop.pick_lang(lang)
    try:
        record = orders.get(code)
    except private_store.StoreUnavailable:
        return HTMLResponse(shop.render_notice("sorry", bundle_is_fixture()), 503, headers=PRIVATE_HEADERS)
    if record is None:
        return HTMLResponse(phone_pages.render_status_missing(shown), 404, headers=PRIVATE_HEADERS)
    seller = catalogue.seller(record["seller_code"])
    return HTMLResponse(phone_pages.render_status(record, seller, shown, called_at=calls.last_call_for(record)),
                        headers=PRIVATE_HEADERS)


async def read_form_or_json(request: Request, limit: int = 4096) -> tuple[dict, bool]:
    """A form is read up to `limit` bytes. JSON is read whole (BodyLimit already refuses more than 64 KB): cut short, a
    talkative seller's words would be broken JSON, and the agent would hear that her call token is wrong."""
    raw = await request.body()
    if "application/json" not in (request.headers.get("content-type") or ""):
        raw = raw[:limit]
    else:
        try:
            data = json.loads(raw.decode("utf-8", "replace") or "{}")
        except ValueError:
            data = {}
        return (data if isinstance(data, dict) else {}), True
    return {k: v[0] for k, v in parse_qs(raw.decode("utf-8", "replace")).items()}, False


@app.post("/api/orders")
async def create_order(request: Request) -> Response:
    """A buyer's request on a "call me through Silah" shop, stored with status waiting (P2). The form gets
    the buyer's order page; JSON gets {ok, order_code, status, page}. No value is logged."""
    form, as_json = await read_form_or_json(request)
    return await run_in_threadpool(_create_order, request, form, as_json)


def _create_order(request: Request, form: dict, as_json: bool) -> Response:
    lang = shop.pick_lang(str(form.get("lang") or ""))
    sticker = str(form.get("sticker") or "")
    if sticker == "000" and is_demo(request) and demo.ready():
        return _sample_order(request, form, lang)
    if sticker not in STICKERS or sticker == "000":
        return JSONResponse({"ok": False, "error": "not_found"}, 404, headers=PRIVATE_HEADERS)
    try:
        state, seller, fixture = resolve(sticker)
    except registry.RegistryUnavailable:
        return JSONResponse({"ok": False, "error": "unavailable"}, 503, headers=PRIVATE_HEADERS)
    if state != "open" or seller.get("order_via") != "silah_call":
        return JSONResponse({"ok": False, "error": "not_found"}, 404, headers=PRIVATE_HEADERS)
    product = next((x for x in seller.get("products", []) if x.get("product_id") == form.get("p")), None)
    code = str(form.get("order_code") or "")
    mine, new_cookie = visitor_for(request)
    if not same_order(seller, code, str(form.get("order_sig") or ""), mine):  # not a code we gave this buyer: never used
        code = (order.code_from(seller["seller_code"], visitor.code_seed(code, mine, seller["seller_code"]))
                if code and mine else order.make_order_code(seller["seller_code"]))
    try:
        quantity = int(str(form.get("quantity") or "1"))
    except ValueError:
        quantity = 0
    consent = form.get("consent") in ("yes", "on", True, "true")
    vid = visitor.verify_aged(request.cookies.get(visitor.COOKIE))  # signed and at least 30 seconds old
    held = stored = False
    said = {"seller_code": seller["seller_code"], "product": product, "quantity": quantity,
            "name": str(form.get("name") or ""), "phone": str(form.get("phone") or ""),
            "deliver_to": str(form.get("deliver_to") or ""), "consent": consent, "visitor": vid}
    try:
        if product is None:
            raise orders.OrderError("bad_code")
        record = orders.sent_before(code=code, **said)  # a double tap, or a reply that never arrived: the same order
        if record is not None:
            return _order_made(record, lang, as_json, 200)
        if form.get("mark") and form.get("mark") != order.mark(product):  # not what the buyer's page showed
            raise orders.OrderError("changed")
        limited = ratelimit.reserve_order(seller["seller_code"], vid)
        if limited is not None:  # no cookie, a fresh one, or over a limit: refused, never stored
            raise orders.OrderError({"seller_limit": "busy", "day_limit": "day"}.get(limited, "wait"))
        held = True  # her place is taken now and given back below if the request is not stored
        record, stored = orders.place(code=code, sticker=sticker, fixture=fixture, origin=origin_hash(request), **said)
    except orders.OrderError as exc:
        if as_json:
            return JSONResponse({"ok": False, "error": exc.reason}, 400, headers=PRIVATE_HEADERS)
        if product is None:  # nothing to show her order of: back to her page, never another product in its place
            return HTMLResponse(shop.render_notice("unknown_product", fixture), 400, headers=PRIVATE_HEADERS)
        keep = {k: str(form.get(k) or "") for k in ("name", "phone", "deliver_to", "consent")}
        html = phone_pages.render_form(seller, sticker, product, max(1, min(quantity, orders.MAX_QUANTITY)), code, lang,
                                       error=exc.reason, values=keep,
                                       sig=visitor.sign_order(code, mine, seller["seller_code"]))
        return with_visitor_cookie(HTMLResponse(html, 400, headers=PRIVATE_HEADERS), request, new_cookie)
    except private_store.StoreUnavailable:
        return HTMLResponse(shop.render_notice("sorry", fixture), 503, headers=PRIVATE_HEADERS)
    finally:
        if held and not stored:  # only a request stored now spends the quota
            ratelimit.refund_order(seller["seller_code"], vid)
    orders.purge_if_due()
    return _order_made(record, lang, as_json, 201 if stored else 200)


def _sample_order(request: Request, form: dict, lang: str) -> Response:
    """One tap on our own laptop: a real order for the sample seller, from an invented buyer (server/demo.py). It takes the
    place of any sample order still waiting, so the call reads this one alone. The limits that guard real sellers from
    strangers are not needed: only our key reaches this."""
    seller = catalogue.standin_seller()
    product = next((x for x in seller["products"] if x.get("product_id") == form.get("p")), None)
    mine, new_cookie = visitor_for(request)
    amount = str(form.get("quantity") or "")
    if product is None or mine is None or form.get("mark") != order.mark(product) or not re.fullmatch(r"[1-9]|1[0-9]|20", amount):
        return RedirectResponse(f"/s/000?lang={lang}", 303, headers=PRIVATE_HEADERS)
    code = str(form.get("order_code") or "")
    if not same_order(seller, code, str(form.get("order_sig") or ""), mine):
        code = order.make_order_code(seller["seller_code"])
    said = {"code": code, "seller_code": seller["seller_code"], "product": product, "quantity": int(amount), "visitor": mine, **demo.BUYER}
    try:
        record = orders.sent_before(**said)  # a double tap is one order
        while record is not None and not orders.is_waiting(record):  # answered on an earlier call, or too old: a new order, never the old yes
            said["code"] = order.code_from(seller["seller_code"], visitor.code_seed(said["code"], mine, seller["seller_code"]))
            record = orders.sent_before(**said)
        if record is None:
            orders.drop_waiting(seller["seller_code"])
            record, _ = orders.place(sticker="000", fixture=True, trusted=True, **said)
    except (orders.OrderError, private_store.StoreUnavailable):
        return HTMLResponse(shop.render_notice("sorry", True), 503, headers=PRIVATE_HEADERS)
    return with_visitor_cookie(_order_made(record, lang, False, 201), request, new_cookie)


def _order_made(record: dict, lang: str, as_json: bool, status: int) -> Response:
    where = f"/o/{record['order_code']}?lang={lang}"
    if as_json:
        return JSONResponse({"ok": True, "order_code": record["order_code"], "status": record["status"], "page": where},
                            status, headers=PRIVATE_HEADERS)
    return RedirectResponse(where, status_code=303, headers=PRIVATE_HEADERS)


def _runner_page(token: str, lang: str) -> HTMLResponse:
    try:
        runner = registry.runner_for_token(token)
    except registry.RegistryUnavailable:
        return HTMLResponse(shop.render_notice("sorry", bundle_is_fixture()), 503, headers=PRIVATE_HEADERS)
    if runner is None:
        return HTMLResponse(shop.render_notice("not_found", bundle_is_fixture()), 404, headers=PRIVATE_HEADERS)
    try:
        mine = orders.for_runner(runner)
        buyers = {r["order_code"]: orders.buyer(r["order_code"]) or {} for r in mine
                  if r["status"] in ("accepted", "changed") and not r.get("handed_over_at")}
    except private_store.StoreUnavailable:
        return HTMLResponse(shop.render_notice("sorry", bundle_is_fixture()), 503, headers=PRIVATE_HEADERS)
    sellers = {code: catalogue.seller(code) or {} for code in {r["seller_code"] for r in mine}}
    return HTMLResponse(phone_pages.render_runner(token, runner, mine, sellers, buyers, lang), headers=PRIVATE_HEADERS)


@app.get("/r/{token}", response_class=HTMLResponse)
def runner_home(token: str, lang: str | None = None) -> HTMLResponse:
    """The Silah Runner's page (P5): today's pickups, each with Picked up, then Handed over."""
    return _runner_page(token, shop.pick_lang(lang))


@app.post("/r/{token}/step")
async def runner_step(request: Request, token: str) -> Response:
    form, _ = await read_form_or_json(request, 1024)
    return await run_in_threadpool(_runner_step, token, form)


def _runner_step(token: str, form: dict) -> Response:
    try:
        runner = registry.runner_for_token(token)
    except registry.RegistryUnavailable:
        return HTMLResponse(shop.render_notice("sorry", bundle_is_fixture()), 503, headers=PRIVATE_HEADERS)
    if runner is None:
        return HTMLResponse(shop.render_notice("not_found", bundle_is_fixture()), 404, headers=PRIVATE_HEADERS)
    lang = shop.pick_lang(str(form.get("lang") or ""))
    try:
        orders.runner_step(runner=runner, code=str(form.get("order_code") or ""), step=str(form.get("step") or ""))
    except orders.OrderError as exc:
        if exc.reason != "done":  # a second tap on the same step is harmless
            return HTMLResponse(shop.render_notice("not_found", bundle_is_fixture()), 400, headers=PRIVATE_HEADERS)
    except private_store.StoreUnavailable:
        return HTMLResponse(shop.render_notice("sorry", bundle_is_fixture()), 503, headers=PRIVATE_HEADERS)
    return RedirectResponse(f"/r/{token}?lang={lang}", status_code=303, headers=PRIVATE_HEADERS)


def _tool(name: str, request: Request, run) -> JSONResponse:
    try:
        agent_tools.check_key(request.headers.get(agent_tools.HEADER))
        return JSONResponse(run(), headers=PRIVATE_HEADERS)
    except agent_tools.ToolError as exc:
        return JSONResponse(agent_tools.error_body(name, exc), exc.status, headers=PRIVATE_HEADERS)
    except (registry.RegistryUnavailable, private_store.StoreUnavailable):
        return JSONResponse({"tool": name, "ok": False, "error": "Silah cannot reach its records right now"}, 503,
                            headers=PRIVATE_HEADERS)


async def _json(request: Request) -> dict:
    data, _ = await read_form_or_json(request, 16384)
    return data


@app.get("/stage", response_class=HTMLResponse)
def stage_page() -> HTMLResponse:
    """The hall screen (server/stage.py): the labelled rehearsal, or one seller's live call with a key after the #."""
    return HTMLResponse(stage.render_page(), headers=PRIVATE_HEADERS)


@app.get("/api/stage")
def api_stage(request: Request, after: int = 0) -> JSONResponse:
    """The hall screen's feed. One answer for every refusal, so it says nothing about a seller."""
    try:
        found = stage.snapshot(request.headers.get(stage.HEADER), after)
    except (registry.RegistryUnavailable, private_store.StoreUnavailable):
        return JSONResponse({"error": "unavailable"}, 503, headers=PRIVATE_HEADERS)
    return JSONResponse(found or {"error": "not_found"}, 200 if found else 404, headers=PRIVATE_HEADERS)


@app.post("/api/agent/tools/create_draft_shop")
async def tool_create_draft_shop(request: Request) -> JSONResponse:
    body = await _json(request)
    return await run_in_threadpool(_tool, "create_draft_shop", request, lambda: agent_tools.create_draft_shop(body))


@app.post("/api/agent/tools/publish_shop")
async def tool_publish_shop(request: Request) -> JSONResponse:
    body = await _json(request)
    return await run_in_threadpool(_tool, "publish_shop", request, lambda: agent_tools.publish_shop(body))


@app.get("/api/agent/tools/get_seller_orders")
def tool_get_seller_orders(request: Request, call_token: str | None = None, lang: str | None = None) -> JSONResponse:
    return _tool("get_seller_orders", request, lambda: agent_tools.get_seller_orders(call_token, lang))


@app.post("/api/agent/tools/set_order_status")
async def tool_set_order_status(request: Request) -> JSONResponse:
    body = await _json(request)
    return await run_in_threadpool(_tool, "set_order_status", request, lambda: agent_tools.set_order_status(body))


@app.get("/api/agent/tools/get_seller_morning_line")
def tool_get_seller_morning_line(request: Request, call_token: str | None = None, lang: str | None = None) -> JSONResponse:
    return _tool("get_seller_morning_line", request, lambda: agent_tools.get_seller_morning_line(call_token, lang))


@app.post("/api/agent/tools/stop_calls")
async def tool_stop_calls(request: Request) -> JSONResponse:
    body = await _json(request)
    return await run_in_threadpool(_tool, "stop_calls", request, lambda: agent_tools.stop_calls(body))


@app.get("/api/agent/calls/due")
def calls_due(request: Request) -> JSONResponse:
    """Who is due a Silah call now (P3), for a scheduler: seller codes and reasons, never a number."""
    return _tool("calls_due", request, lambda: {"ok": True, "due": calls.due()})


for route in app.routes:  # HEAD is answered like GET on every page above (link checkers, uptime checks, QR scanners)
    if isinstance(route, Route) and "GET" in route.methods:
        route.methods.add("HEAD")
app.mount("/", StaticFiles(directory=static_root(), html=False, check_dir=False), name="site")
