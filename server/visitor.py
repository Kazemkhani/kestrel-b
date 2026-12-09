"""The anonymous visitor id, issued by the server.

A cookie holds a random id (16 hex characters) and an HMAC-SHA256 signature
over it: "<id>.<signature>". The signing key comes from the environment
variable SILAH_VISITOR_KEY (set at deploy time, like PRESENTER_CODE; never in
a file). Without it the server signs with DEVELOPMENT_KEY, which is public,
labelled, and fit only for a laptop: WP-04 must set the real key.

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

COOKIE = "silah_v"
MAX_AGE_SECONDS = 60 * 60 * 24 * 60
DEVELOPMENT_KEY = "DEVELOPMENT KEY, NOT A SECRET: set SILAH_VISITOR_KEY before any deploy"
SHAPE = re.compile(r"^([0-9a-f]{16})\.([0-9a-f]{32})$")


def using_development_key() -> bool:
    return not os.environ.get("SILAH_VISITOR_KEY")


def _key() -> bytes:
    return (os.environ.get("SILAH_VISITOR_KEY") or DEVELOPMENT_KEY).encode("utf-8")


def _sign(vid: str) -> str:
    return hmac.new(_key(), vid.encode("ascii"), hashlib.sha256).hexdigest()[:32]


def issue() -> str:
    vid = secrets.token_hex(8)
    return f"{vid}.{_sign(vid)}"


def verify(value: str | None) -> str | None:
    """The visitor id if the cookie value is well formed and correctly signed, else None."""
    if not value or len(value) > 64:
        return None
    match = SHAPE.match(value)
    if not match:
        return None
    vid, sig = match.groups()
    return vid if hmac.compare_digest(sig, _sign(vid)) else None
