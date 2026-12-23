"""Silah contract v1 checker.

Usage: uv run python contract/check.py <folder>

Reads every .json file under the folder and prints one line per failure,
starting "CONTRACT FAIL:", then exits 1; or prints
"CONTRACT OK: <n> files, fixture=<true|false>" and exits 0.

The rules are written out in docs/CONTRACT.md. check_event() checks one
event object against the event shape in docs/CONTRACT.md section 5.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # run as a script: make the onboard package importable
    sys.path.insert(0, str(ROOT))

from onboard import numbers  # noqa: E402  the one rule that turns the seller's words into a price

CONTRACT_VERSION = "1"
PRODUCT = "silah"
PLACEHOLDER_NUMBER = "971000000000"

KINDS = {"measured", "simulated"}
# Visitor languages. ru and zh added at v1 on 10 December 2026 (Amir); tl stays known.
LANGUAGES = {"ar", "en", "hi", "ur", "ml", "ru", "zh", "tl"}
EMIRATES = {
    "al_dhafra",
    "abu_dhabi",
    "dubai",
    "sharjah",
    "ajman",
    "uaq",
    "rak",
    "fujairah",
    "outside_uae",
}
EVENT_TYPES = {"scan", "lang", "emirate", "tap", "confirm"}
CONFIRMS = {"received", "answered", "sold"}
STALL_KINDS = {"dates", "food", "craft", "other"}
PLACEMENTS = {"stall", "box", "spare"}

SELLER_CODE = re.compile(r"^S-\d\d$")
REHEARSAL_SELLER = re.compile(r"^S-9\d$")
STICKER = re.compile(r"^\d{3}$")
# Order code: seller code without its hyphen, a hyphen, six characters
# from an alphabet without 0, O, 1 or I (docs/CONTRACT.md section 5).
ORDER_CODE = re.compile(r"^S\d\d-[2-9A-HJ-NP-Z]{6}$")
UAE_TIME = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+04:00$")
EVENT_ID = re.compile(r"^[0-9a-f]{16}$")

# A run of 9 or more digits beginning 971 or 05, or a UAE mobile number
# written with spaces or hyphens. The placeholder is the one allowed run.
PHONE_RUN = re.compile(r"(?<![0-9])(?:971[0-9]{6,}|05[0-9]{7,})")
PHONE_SPACED = re.compile(r"(?<![0-9])(?:\+?971|0)[ -]?5[0-9][ -]?[0-9]{3}[ -]?[0-9]{4}(?![0-9])")

PRINTED = {f"{n:03d}" for n in range(1, 61)}
REHEARSAL = {f"{n:03d}" for n in range(90, 100)}

REQUIRED_KEYS = {
    "meta.json": [
        "contract_version",
        "product",
        "built_at",
        "commit",
        "period",
        "sources",
        "languages",
    ],
    "stickers.json": ["stickers"],
    "funnel.json": ["period", "excluded", "total", "by_seller"],
    "arcs.json": ["stalls", "arcs"],
    "summary.json": ["headline"],
    "proof/tests.json": ["tests"],
}
SELLER_KEYS = [
    "seller_code",
    "stall_name",
    "market",
    "stall_kind",
    "products",
    "intro_ar",
    "intro_en",
    "delivery",
    "machine_translated_languages",
    "consent_tier",
    "voice_playable",
    "voice_note",
    "stickers",
    "status",
]
MORNING_KEYS = [
    "seller_code",
    "date",
    "counts_used",
    "text_ar",
    "text_en",
    "audio",
    "text_checked_by_role",
]
FUNNEL_METRICS = [
    "stickers_placed",
    "unique_scans",
    "languages_chosen",
    "order_taps",
    "enquiries_confirmed",
    "orders_confirmed",
    "after_24h_taps",
    "after_24h_enquiries_confirmed",
    "taps_not_counted",
    "taps_not_counted_by_reason",
]
EVENT_KEYS = {
    "event_id",
    "ts",
    "type",
    "sticker",
    "seller_code",
    "product_id",
    "lang",
    "emirate",
    "visitor",
    "order_code",
    "confirm",
    "team_device",
    "fixture",
}


def phone_numbers(text: str) -> list[str]:
    """Every phone-shaped run in the text, except the placeholder."""
    found = [m.group(0) for m in PHONE_RUN.finditer(text)]
    found += [m.group(0) for m in PHONE_SPACED.finditer(text)]
    return [f for f in found if f != PLACEHOLDER_NUMBER]


def _walk(obj, where):
    """Yield (where, dict) for every dict inside obj."""
    if isinstance(obj, dict):
        yield where, obj
        for key, value in obj.items():
            yield from _walk(value, f"{where}/{key}")
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            yield from _walk(value, f"{where}/{i}")


def _nonempty(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_number_object(d: dict, where: str) -> list[str]:
    errors = []
    if d.get("kind") not in KINDS:
        errors.append(f"{where}: number object kind must be measured or simulated")
    if not _nonempty(d.get("source")):
        errors.append(f"{where}: number object needs a non-empty source")
    if not _nonempty(d.get("unit")):
        errors.append(f"{where}: number object needs a non-empty unit")
    if d.get("kind") == "simulated" and not _nonempty(d.get("assumption")):
        errors.append(f"{where}: simulated number object needs an assumption")
    value = d.get("value")
    if value is None:
        if not _nonempty(d.get("why_missing")):
            errors.append(f"{where}: null value needs a why_missing sentence")
    elif isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"{where}: value must be a number or null")
    return errors


def check_series(d: dict, where: str) -> list[str]:
    errors = []
    years, values = d.get("years"), d.get("values")
    if not isinstance(years, list) or not isinstance(values, list) or len(years) != len(values):
        errors.append(f"{where}: series needs years and values lists of equal length")
    for key in ("kind", "unit", "source"):
        if key not in d:
            errors.append(f"{where}: series needs {key}")
    if d.get("kind") not in KINDS:
        errors.append(f"{where}: series kind must be measured or simulated")
    return errors


def check_stickers(data: dict, rel: str) -> list[str]:
    errors = []
    entries = data.get("stickers")
    if not isinstance(entries, list):
        return [f"{rel}: stickers must be a list"]
    seen = []
    for i, entry in enumerate(entries):
        where = f"{rel}/stickers/{i}"
        if not isinstance(entry, dict):
            errors.append(f"{where}: each sticker must be an object")
            continue
        number = entry.get("number")
        seen.append(number)
        if number not in PRINTED and number not in REHEARSAL:
            errors.append(f"{where}: sticker {number!r} is not allowed (001 to 060, or 090 to 099; 000 is never printed)")
            continue
        code = entry.get("seller_code")
        if code is not None and not (isinstance(code, str) and SELLER_CODE.match(code)):
            errors.append(f"{where}: seller_code must be S-nn or null")
        elif number in REHEARSAL and code is not None and not REHEARSAL_SELLER.match(code):
            errors.append(f"{where}: sticker {number} may be bound only to S-90 to S-99")
        elif number in PRINTED and code is not None and REHEARSAL_SELLER.match(code):
            errors.append(f"{where}: seller {code} may be bound only to stickers 090 to 099")
        if entry.get("placement") not in PLACEMENTS:
            errors.append(f"{where}: placement must be stall, box or spare")
        if "bound_at" not in entry:
            errors.append(f"{where}: bound_at is required (a time or null)")
    if len(seen) != len(set(seen)):
        errors.append(f"{rel}: a sticker number appears twice")
    for number in sorted(PRINTED - set(seen)):
        errors.append(f"{rel}: sticker {number} is missing")
    return errors


def check_seller(data: dict, rel: str) -> list[str]:
    errors = [f"{rel}: missing key {k}" for k in SELLER_KEYS if k not in data]
    code = data.get("seller_code")
    expected = Path(rel).stem
    if code != expected or not (isinstance(code, str) and SELLER_CODE.match(code)):
        errors.append(f"{rel}: seller_code {code!r} must be S-nn and match the file name {expected}")
    if data.get("stall_kind") not in STALL_KINDS:
        errors.append(f"{rel}: stall_kind must be one of {sorted(STALL_KINDS)}")
    if data.get("status") not in ("open", "closed"):
        errors.append(f"{rel}: status must be open or closed")
    if not isinstance(data.get("voice_playable"), bool):
        errors.append(f"{rel}: voice_playable must be true or false")
    products = data.get("products")
    if not isinstance(products, list):
        errors.append(f"{rel}: products must be a list")
        products = []
    for i, product in enumerate(products):
        where = f"{rel}/products/{i}"
        for key in ("product_id", "names", "price", "unit_label", "photo"):
            if key not in product:
                errors.append(f"{where}: missing key {key}")
        price = product.get("price")
        if isinstance(price, dict) and price.get("unit") != "AED":
            errors.append(f"{where}/price: unit must be AED")
    if data.get("voice_playable") is True and not _nonempty(data.get("voice_note")):
        errors.append(f"{rel}: voice_playable is true but voice_note has no path")
    for lang in data.get("languages") or []:
        if lang not in LANGUAGES:
            errors.append(f"{rel}: unknown language {lang!r}")
    if "made_by" in data:  # a voice-made entry: every price traceable to the transcript
        errors += check_voice_made(data, rel, products)
    for sticker in data.get("stickers") or []:
        if sticker not in PRINTED and sticker not in REHEARSAL:
            errors.append(f"{rel}: sticker {sticker!r} is not a printed or rehearsal number")
    return errors


def check_voice_made(data: dict, rel: str, products: list) -> list[str]:
    """Docs/CONTRACT.md section 2.1.1. The invented stand-in: the price is the number code reads from the seller's
    words (quotes.price), and those words are in transcript_ar. A real seller: the entry holds none of her raw
    words, because she never heard them read back; code checked the price in the draft, before she said yes."""
    errors = []
    transcript = data.get("transcript_ar")  # published only for the invented stand-in
    if transcript is not None and not _nonempty(transcript):
        errors.append(f"{rel}: transcript_ar, when present, must be text")
        return errors
    if transcript is not None and any((p.get("price") or {}).get("kind") != "simulated" for p in products):
        errors.append(f"{rel}: transcript_ar is published only for the invented stand-in (every price simulated)")
    for i, product in enumerate(products):
        where = f"{rel}/products/{i}"
        quotes = product.get("quotes")
        if transcript is None:
            if "quotes" in product:
                errors.append(f"{where}: a seller's raw words (quotes) are never in a public entry")
            continue
        if not isinstance(quotes, dict):
            errors.append(f"{where}: a voice-made product needs quotes (name, unit, price)")
            continue
        if not numbers.in_transcript(quotes.get("name"), transcript):
            errors.append(f"{where}: the name quote is not in the transcript")
        if quotes.get("unit") is not None and not numbers.in_transcript(quotes["unit"], transcript):
            errors.append(f"{where}: the unit quote is not in the transcript")
        price = product.get("price") if isinstance(product.get("price"), dict) else {}
        value = price.get("value")
        quote = quotes.get("price")
        if quote is None:
            if value is not None:
                errors.append(f"{where}: price has a value but the seller said no price words")
            continue
        read, why = numbers.price_in_transcript(quote, transcript)
        if read is None:
            errors.append(f"{where}: the price quote fails the traceability rule: {why}")
        elif value is not None and value != read:
            errors.append(f"{where}: price {value} is not the number in the seller's words ({read})")
    return errors


def check_morning(data: dict, rel: str) -> list[str]:
    errors = [f"{rel}: missing key {k}" for k in MORNING_KEYS if k not in data]
    parts = Path(rel).parts
    if len(parts) == 3 and data.get("seller_code") != parts[1]:
        errors.append(f"{rel}: seller_code must match the folder name")
    return errors


def check_funnel(data: dict, rel: str) -> list[str]:
    errors = []
    blocks = [("total", data.get("total"))]
    blocks += [(f"by_seller/{k}", v) for k, v in (data.get("by_seller") or {}).items()]
    for name, block in blocks:
        if not isinstance(block, dict):
            errors.append(f"{rel}/{name}: must be an object")
            continue
        for metric in FUNNEL_METRICS:
            if metric not in block:
                errors.append(f"{rel}/{name}: missing {metric}")
    return errors


def check_file(rel: str, data) -> list[str]:
    errors = []
    if not isinstance(data, dict):
        return [f"{rel}: top level must be an object"]
    if not isinstance(data.get("fixture"), bool):
        errors.append(f"{rel}: top-level fixture must be true or false")
    for key in REQUIRED_KEYS.get(rel, []):
        if key not in data:
            errors.append(f"{rel}: missing key {key}")
    if rel == "meta.json":
        if data.get("contract_version") != CONTRACT_VERSION:
            errors.append(f"{rel}: contract_version must be {CONTRACT_VERSION!r}")
        if data.get("product") != PRODUCT:
            errors.append(f"{rel}: product must be {PRODUCT!r}")
        for lang in data.get("languages") or []:
            if lang not in LANGUAGES:
                errors.append(f"{rel}: unknown language {lang!r}")
    if rel == "stickers.json":
        errors += check_stickers(data, rel)
    if rel == "funnel.json":
        errors += check_funnel(data, rel)
    if rel.startswith("sellers/"):
        errors += check_seller(data, rel)
    if rel.startswith("morning/"):
        errors += check_morning(data, rel)
    for where, d in _walk(data, rel):
        if "value" in d and "unit" in d:
            errors += check_number_object(d, where)
        if "years" in d or "values" in d:
            errors += check_series(d, where)
    return errors


def check_folder(folder) -> tuple[list[str], int, bool | None]:
    """Check every .json under folder. Returns (errors, file count, fixture flag)."""
    folder = Path(folder)
    files = sorted(p for p in folder.rglob("*.json") if p.is_file())
    if not files:
        return [f"{folder}: no JSON files found"], 0, None
    errors: list[str] = []
    flags: dict[str, bool] = {}
    for path in files:
        rel = path.relative_to(folder).as_posix()
        text = path.read_text(encoding="utf-8")
        for found in phone_numbers(text):
            errors.append(f"{rel}: phone-shaped number {found[:4]}... is not allowed (only the placeholder)")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            errors.append(f"{rel}: not valid JSON ({exc.msg} at line {exc.lineno})")
            continue
        errors += check_file(rel, data)
        if isinstance(data, dict) and isinstance(data.get("fixture"), bool):
            flags[rel] = data["fixture"]
    values = set(flags.values())
    if len(values) > 1:
        errors.append("fixture flags disagree: " + ", ".join(f"{k}={v}" for k, v in sorted(flags.items())))
    fixture = values.pop() if len(values) == 1 else None
    return errors, len(files), fixture


def check_event(event) -> list[str]:
    """Check one event object against docs/CONTRACT.md section 5."""
    if not isinstance(event, dict):
        return ["event must be an object"]
    errors = []
    keys = set(event)
    for key in sorted(EVENT_KEYS - keys):
        errors.append(f"event: missing key {key}")
    for key in sorted(keys - EVENT_KEYS):
        errors.append(f"event: key {key} is not in the event shape (nothing personal is stored)")
    if not (isinstance(event.get("event_id"), str) and EVENT_ID.match(event["event_id"])):
        errors.append("event: event_id must be 16 hex characters")
    if not (isinstance(event.get("ts"), str) and UAE_TIME.match(event["ts"])):
        errors.append("event: ts must be ISO 8601 in UAE time with +04:00")
    if event.get("type") not in EVENT_TYPES:
        errors.append(f"event: type must be one of {sorted(EVENT_TYPES)}")
    if not (isinstance(event.get("sticker"), str) and STICKER.match(event["sticker"])):
        errors.append("event: sticker must be three digits")
    code = event.get("seller_code")
    if code is not None and not (isinstance(code, str) and SELLER_CODE.match(code)):
        errors.append("event: seller_code must be S-nn or null")
    if event.get("lang") is not None and event.get("lang") not in LANGUAGES:
        errors.append("event: lang must be a known language or null")
    if event.get("emirate") is not None and event.get("emirate") not in EMIRATES:
        errors.append("event: emirate must be a known value or null")
    order_code = event.get("order_code")
    if order_code is not None and not (isinstance(order_code, str) and ORDER_CODE.match(order_code)):
        errors.append("event: order_code must look like S02-7K3QMA (six characters, no 0, O, 1 or I after the hyphen)")
    if event.get("type") in ("tap", "confirm") and order_code is None:
        errors.append("event: a tap or confirm needs an order_code")
    if event.get("confirm") is not None and event.get("confirm") not in CONFIRMS:
        errors.append("event: confirm must be received, answered, sold or null")
    if event.get("type") == "confirm" and event.get("confirm") is None:
        errors.append("event: a confirm event needs confirm set")
    for key in ("team_device", "fixture"):
        if not isinstance(event.get(key), bool):
            errors.append(f"event: {key} must be true or false")
    visitor = event.get("visitor")
    if visitor is not None and not isinstance(visitor, str):
        errors.append("event: visitor must be a string or null")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python contract/check.py <folder>")
        return 2
    errors, n, fixture = check_folder(argv[1])
    if errors:
        for line in errors:
            print(f"CONTRACT FAIL: {line}")
        return 1
    print(f"CONTRACT OK: {n} files, fixture={'true' if fixture else 'false'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
