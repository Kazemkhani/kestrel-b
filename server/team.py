"""Team devices: a teammate's phone marks itself once, and its events say team_device true.

Every count leaves team-device events out (docs/CONTRACT.md section 5, pack 04), so rehearsals and our own
checks never become evidence. A phone is marked by opening /team and entering the presenter code
(PRESENTER_CODE, set at deploy time like SILAH_VISITOR_KEY, never in a file). The cookie holds no secret: it
is an HMAC of a fixed word under the visitor key, so it cannot be made without the server's key.
"""

from __future__ import annotations

import hashlib
import hmac
import os

from server import visitor

COOKIE = "silah_team"
MAX_AGE_SECONDS = 60 * 60 * 24 * 30


def _mark() -> str:
    return hmac.new(visitor._key(), b"silah team device", hashlib.sha256).hexdigest()[:32]


def is_team(cookie: str | None) -> bool:
    return bool(cookie) and not visitor.using_development_key() and hmac.compare_digest(cookie, _mark())


def code_ok(code: str | None) -> bool:
    expected = os.environ.get("PRESENTER_CODE") or ""
    return bool(expected) and bool(code) and hmac.compare_digest(code.encode(), expected.encode())


def cookie_value() -> str:
    return _mark()
