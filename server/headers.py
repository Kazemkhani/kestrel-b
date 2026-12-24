"""Browser safety headers on every answer (found missing on the live site in an end-to-end test, 24 Dec 2026).

- X-Content-Type-Options: nosniff, so a file is only ever read as the type it is served as;
- X-Frame-Options: DENY and Content-Security-Policy: frame-ancestors 'none', so no other site can show a Silah page
  inside its own and trick a click on a seller's or runner's buttons (no Silah page is ever shown in a frame);
- Referrer-Policy: strict-origin-when-cross-origin, unless the page set its own (private pages send no-referrer);
- Strict-Transport-Security for a year, only on a request that came over https, so a laptop on http still works.

A header the page already set is left as it is.
"""

from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send

ALWAYS = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"content-security-policy", b"frame-ancestors 'none'"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
)
HSTS = (b"strict-transport-security", b"max-age=31536000")


def over_https(scope: Scope) -> bool:
    if scope.get("scheme") == "https":
        return True
    forwarded = dict(scope.get("headers") or []).get(b"x-forwarded-proto", b"")
    return forwarded.split(b",")[0].strip() == b"https"


class SecurityHeaders:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        wanted = ALWAYS + ((HSTS,) if over_https(scope) else ())

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                have = {k.lower() for k, _ in headers}
                headers += [(k, v) for k, v in wanted if k not in have]
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)
