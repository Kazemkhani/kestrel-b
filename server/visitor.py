"""The anonymous visitor id, issued by the server.

A cookie holds a random id (16 hex characters), the time it was issued (Unix
seconds) and an HMAC-SHA256 signature over both: "<id>.<issued>.<signature>".
A tap is counted as a signed visitor's only once the cookie is at least
MIN_AGE_SECONDS old, so a fresh cookie fetched for every request earns
nothing beyond the unsigned bucket. The signing key comes from the environment
variable SILAH_VISITOR_KEY (set at deploy time, like PRESENTER_CODE; never in
a file). It fails closed: without the key the server refuses to start unless
OFFLINE=1 (a laptop), and while the public DEVELOPMENT_KEY is in use verify()
treats every cookie as unsigned, so a forged cookie earns nothing.

The id says nothing about the person: no name, number, IP address or place
(pack 04-PRODUCT-SILAH.md section 8). It only joins a visitor's first scan
to a later tap and keeps one visitor's taps from counting more than the limit.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import time

COOKIE = "silah_v"
MAX_AGE_SECONDS = 60 * 60 * 24 * 60
DEVELOPMENT_KEY = "DEVELOPMENT KEY, NOT A SECRET: set SILAH_VISITOR_KEY before any deploy"
MIN_AGE_SECONDS = 30
FUTURE_SLACK_SECONDS = 60
SHAPE = re.compile(r"^([0-9a-f]{16})\.([0-9]{10})\.([0-9a-f]{32})$")
clock = time.time


def using_development_key() -> bool:
    return not os.environ.get("SILAH_VISITOR_KEY")


def check_startup() -> None:
    """Refuse to run online without a real signing key."""
    if using_development_key() and os.environ.get("OFFLINE") != "1":
        raise RuntimeError(
            "SILAH_VISITOR_KEY is not set. Set it (from Secret Manager at deploy) or run with OFFLINE=1 on a laptop."
        )


def _key() -> bytes:
    return (os.environ.get("SILAH_VISITOR_KEY") or DEVELOPMENT_KEY).encode("utf-8")


def _sign(vid: str, issued: str) -> str:
    return hmac.new(_key(), f"{vid}.{issued}".encode("ascii"), hashlib.sha256).hexdigest()[:32]


def sign_order(code: str | None, vid: str | None, seller_code: str) -> str:
    """The mark that travels beside an order code (?s= beside ?c=, order_sig beside order_code): this server gave this
    code to this visitor for this seller. "" when there is nobody to give it to: such a code is never taken back."""
    if not code or not vid or using_development_key():
        return ""
    return hmac.new(_key(), f"order code\n{code}\n{vid}\n{seller_code}".encode(), hashlib.sha256).hexdigest()[:32]


def owns_order(sig: str | None, code: str | None, vid: str | None, seller_code: str) -> bool:
    """True only for a code this server gave to this same visitor for this same seller. Without it, anyone could send a
    buyer a link holding a code of their own choosing, and then follow that buyer's order at /o/<code>."""
    expected = sign_order(code, vid, seller_code)
    return bool(expected) and hmac.compare_digest(expected.encode(), str(sig or "").encode("utf-8", "replace"))


def code_seed(given: str, vid: str, seller_code: str) -> bytes:
    """Secret bytes for the code that replaces a refused one: the same for a double tap, and known to nobody else."""
    return hmac.new(_key(), f"new order code\n{given}\n{vid}\n{seller_code}".encode("utf-8", "replace"), hashlib.sha256).digest()


def issue(now: float | None = None) -> str:
    vid = secrets.token_hex(8)
    issued = str(int(clock() if now is None else now))
    return f"{vid}.{issued}.{_sign(vid, issued)}"


def verify(value: str | None, now: float | None = None) -> str | None:
    """The visitor id if the cookie is well formed, correctly signed and not from the future, else None."""
    if using_development_key() or not value or len(value) > 80:
        return None
    match = SHAPE.match(value)
    if not match:
        return None
    vid, issued, sig = match.groups()
    if not hmac.compare_digest(sig, _sign(vid, issued)):
        return None
    if int(issued) > (clock() if now is None else now) + FUTURE_SLACK_SECONDS:
        return None
    return vid


def verify_aged(value: str | None, now: float | None = None) -> str | None:
    """The visitor id only if verify() accepts it and the cookie is at least MIN_AGE_SECONDS old."""
    now = clock() if now is None else now
    vid = verify(value, now=now)
    if vid is None:
        return None
    issued = int(value.split(".")[1])
    return vid if now - issued >= MIN_AGE_SECONDS else None
