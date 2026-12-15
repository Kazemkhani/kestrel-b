"""Record a carrier's sandbox answer into shipping/fixtures/, with keys and account numbers removed.

Usage (keys in the environment, never on the command line):
    uv run python -m shipping.record                              every carrier with keys, Liwa to Dubai, 2 kg -> ok.json
    uv run python -m shipping.record --carrier ups --town ghayathi --name not_available

Prints one line per carrier: what was written, or why nothing was. Never
prints a key, a token or the response body.
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import re
import sys
from typing import Any

import httpx

from shipping.carriers import ALL, BY_KEY, Carrier
from shipping.examples import FOLDER
from shipping.places import BadInput, Parcel, parse

# Matched against whole words of a field name (split at camelCase, _, - and spaces), so "pin" catches
# AccountPin but never ShippingCharges, and "client" catches client_id but never a price field.
ACCOUNT_WORDS = {"account", "pin", "password", "passwd", "username", "user", "client", "secret", "token", "key", "apikey"}
SHIPPER_NUMBER = re.compile(r"shipper ?number", re.I)


def is_account_field(name: str) -> bool:
    """True if a field name names an account or a credential."""
    text = str(name)
    if SHIPPER_NUMBER.search(text):
        return True
    words = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).lower()
    return any(w in ACCOUNT_WORDS for w in re.split(r"[\s_\-.]+", words) if w)


def scrub(value: Any, secrets: set[str]) -> Any:
    """Replace every key value, and every field that names an account or credential, with REDACTED."""
    if isinstance(value, dict):
        return {k: "REDACTED" if is_account_field(k) and isinstance(v, (str, int)) else scrub(v, secrets) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v, secrets) for v in value]
    if isinstance(value, str):
        for secret in secrets:
            value = value.replace(secret, "REDACTED")
    return value


async def record(carrier: Carrier, parcel: Parcel, name: str) -> str:
    creds = carrier.creds(os.environ)
    if creds is None:
        return f"{carrier.key}: skipped, set {', '.join(carrier.env)}"
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
        try:
            status, body = await asyncio.wait_for(carrier.ask(client, parcel, creds), 10.0)
        except Exception as problem:  # noqa: BLE001 - report the kind only, never the text
            return f"{carrier.key}: no answer ({type(problem).__name__})"
    if body is None:
        return f"{carrier.key}: HTTP {status} with no JSON body, nothing written"
    today = dt.date.today().isoformat()
    doc = {
        "about": (
            f"Recorded from the {carrier.name} sandbox on {today}: {parcel.town_name} to {parcel.city_name}, "
            f"{parcel.kg:g} kg. Keys and account fields replaced with REDACTED. A test price, not an offer."
        ),
        "recorded": today,
        "http_status": status,
        "body": scrub(body, {v for v in creds.values() if len(v) >= 4}),
    }
    path = FOLDER / carrier.key / f"{name}.json"
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    reading = carrier.parse(status, body, "sandbox")
    return f"{carrier.key}: HTTP {status}, read as {reading.status}, wrote {path.relative_to(FOLDER.parent.parent)}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--carrier", choices=sorted(BY_KEY), help="one carrier; default every carrier with keys")
    ap.add_argument("--town", default="liwa")
    ap.add_argument("--city", default="dubai")
    ap.add_argument("--kg", default="2")
    ap.add_argument("--name", default="ok", choices=("ok", "ok_abroad", "not_available"))
    args = ap.parse_args()
    try:
        parcel = parse(args.town, args.city, args.kg)
    except BadInput as problem:
        print(f"RECORD FAIL: {problem}")
        return 1
    carriers = [BY_KEY[args.carrier]] if args.carrier else list(ALL)

    async def every() -> list[str]:
        return await asyncio.gather(*(record(c, parcel, args.name) for c in carriers))

    for line in asyncio.run(every()):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
