"""How pages and files travel to a cheap phone on 4G: text is gzipped, pictures and fonts are cached.

Text (HTML, CSS, JavaScript, JSON, SVG) is compressed with gzip when the browser asks for it. Media (audio,
pictures, fonts) is never compressed (it already is) and is never touched on the way, so range requests
for audio keep working. The site's own fonts, film stills and vendored code are cached for a day; its CSS
and JavaScript for five minutes, so a change reaches visitors soon. Pages keep their own Cache-Control
(the shop and order pages are no-store).
"""

from __future__ import annotations

import re

from starlette.middleware.gzip import GZipMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MEDIA = re.compile(r"(\.(mp3|m4a|mp4|wav|ogg|webm|aac|jpe?g|png|webp|avif|woff2|ico)$)|^/m/")
LONG = re.compile(r"^/shop/(fonts|art|photo|vendor|film)/")
SHORT = re.compile(r"^/shop/[^/]+\.(css|js)$|^/shop/brand/")


class Delivery:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.gzip = GZipMiddleware(app, minimum_size=800)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        cache = "public, max-age=86400" if LONG.match(path) else "public, max-age=300" if SHORT.match(path) else None

        async def send_with_cache(message: Message) -> None:
            if cache and message["type"] == "http.response.start" and message.get("status") in (200, 206):
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"cache-control"]
                headers.append((b"cache-control", cache.encode()))
                message = {**message, "headers": headers}
            await send(message)

        if MEDIA.search(path):
            await self.app(scope, receive, send_with_cache)
        else:
            await self.gzip(scope, receive, send_with_cache)
