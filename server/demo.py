"""The team's own laptop on the sample shop: there, "Silah calls her" makes a real order that Silah reads out on a real call.

Everyone else who opens the sample shop is shown the call from both phones instead (/twin): a stranger's tap must never
ring the phone in our seller's hand, or add an order to the call the hall is watching.

A laptop is ours once it has opened /demo/<key>. The key is the time it ends and an HMAC of it under SILAH_CALL_TOKEN_KEY,
so it needs no new secret, runs out by itself and cannot be made without the server's key. It opens nothing else: no tool
of the seller line and no page takes it. The order holds an invented buyer, so nobody types a name or a number on stage.

    python -m server.demo          # prints the path to open on our laptop, good for 3 days
"""

from __future__ import annotations

import hashlib
import hmac
import re
import time

from server import call_token, registry

COOKIE = "silah_demo"
SELLER = "S-00"
TTL_SECONDS = 3 * 24 * 60 * 60
SHAPE = re.compile(r"([0-9]{10})-([0-9a-f]{64})", re.ASCII)
BUYER = {"name": "Sample buyer", "phone": "+12025550100", "deliver_to": "liwa", "consent": True}  # 555-01xx is kept for fiction
clock = time.time  # replaced in tests


def _sign(expires: str) -> str:
    return hmac.new(call_token._key(), f"sample shop demo\n{expires}".encode(), hashlib.sha256).hexdigest()


def mint(ttl: int = TTL_SECONDS) -> str:
    expires = f"{int(clock()) + int(ttl):010d}"
    return f"{expires}-{_sign(expires)}"


def ends(key: str | None) -> int | None:
    """When this key runs out, if it is one of ours and still good; else None."""
    m = SHAPE.fullmatch(key or "")
    try:
        good = bool(m) and hmac.compare_digest(_sign(m[1]), m[2]) and int(m[1]) > clock()
    except call_token.BadToken:  # no key on this server: nothing is ours
        return None
    return int(m[1]) if good else None


def ready() -> bool:
    """The sample seller can be called: she is open in the private registry and the phone in our seller's hand is hers."""
    try:
        return registry.status_for(SELLER) == "open" and bool(registry.call_number_for(SELLER))
    except registry.RegistryUnavailable:
        return False


if __name__ == "__main__":
    print(f"/demo/{mint()}")
