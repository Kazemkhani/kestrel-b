"""Per-call tokens: the server, never the caller, says which seller a call is about.

When Silah places a call (server/calls.py), or a teammate or runner starts one for a seller who agreed, the
server mints a short-lived token signed with SILAH_CALL_TOKEN_KEY (a secret in the deploy's environment,
name only in .env.example) that binds the seller code and the call's purpose:

    <seller_code>.<purpose>.<expires, unix seconds>.<HMAC-SHA256, hex>

The hall screen's key (purpose stage) also carries the random id of the one opening it was made for, before the
signature, and is made only by server/stage.py: closing or opening the screen again ends every earlier key.

It travels to the ElevenLabs agent as the dynamic variable `call_token`, and every seller line tool reads
the seller from the verified token alone; a raw seller_code in a request is ignored. No key set: no token
is minted and every token is refused (fail closed).

    python -m server.call_token mint --seller S-01 --purpose shop   # prints one token, valid 2 hours
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sys
import time

PURPOSES = ("shop", "orders", "morning", "stage")  # stage: the hall screen may read one call (server/stage.py)
TTL_SECONDS = 2 * 60 * 60
SHAPE = re.compile(r"^(S-\d\d)\.(?:(shop|orders|morning)|stage)\.(\d{10})\.(?(2)|([0-9a-f]{32})\.)([0-9a-f]{64})$")
clock = time.time  # replaced in tests


class BadToken(Exception):
    """The token is missing, malformed, expired, or not signed with this deploy's key."""


def _key() -> bytes:
    key = os.environ.get("SILAH_CALL_TOKEN_KEY") or ""
    if len(key) < 24:
        raise BadToken("SILAH_CALL_TOKEN_KEY is not set")
    return key.encode()


def _sign(body: str) -> str:
    return hmac.new(_key(), body.encode(), hashlib.sha256).hexdigest()


def mint(seller_code: str, purpose: str, ttl: int = TTL_SECONDS, opening: str = "") -> str:
    if not re.fullmatch(r"S-\d\d", seller_code or "") or purpose not in PURPOSES:
        raise ValueError("seller must be S-nn and purpose shop, orders, morning or stage")
    if (purpose == "stage") != bool(re.fullmatch(r"[0-9a-f]{32}", opening)):
        raise ValueError("a stage key belongs to one opening: python -m server.stage open")
    body = f"{seller_code}.{purpose}.{int(clock()) + int(ttl):010d}" + (f".{opening}" if opening else "")
    return f"{body}.{_sign(body)}"


def verify(token: str | None, purposes: tuple[str, ...]) -> str:
    """The seller code the token was minted for, if it is genuine, unexpired and for one of these purposes."""
    return read(token, purposes)[0]


def read(token: str | None, purposes: tuple[str, ...]) -> tuple[str, str]:
    """(the seller code, the opening it was made for: "" unless it is a stage key), checked like verify()."""
    m = SHAPE.fullmatch(token) if isinstance(token, str) and "\n" not in token else None
    if not m:
        raise BadToken("no valid call token")
    seller, purpose, expires, opening, sig = m.groups()
    purpose, opening = purpose or "stage", opening or ""
    if not hmac.compare_digest(_sign(token.rpartition(".")[0]), sig):
        raise BadToken("no valid call token")
    if int(expires) < clock():
        raise BadToken("the call token has expired")
    if purpose not in purposes:  # the agent reads this: name the call's real job so it carries on, never hangs up
        raise BadToken(f"wrong tool: this is a {purpose} call, so use the {purpose} tools and do not end the call")
    return seller, opening


def main(argv=None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Mint one call token for a seller who agreed to this call")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mint")
    m.add_argument("--seller", required=True)
    m.add_argument("--purpose", default="orders", choices=PURPOSES[:3])
    args = ap.parse_args(argv)
    try:
        print(mint(args.seller, args.purpose))
    except (BadToken, ValueError) as exc:
        print(f"MINT FAIL: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
