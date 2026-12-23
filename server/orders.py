"""Orders for sellers without WhatsApp (docs/PHONE-ROUTE.md P2 to P5).

A buyer on a "call me through Silah" shop sends a request: product, quantity, her name and phone, where it
should reach her. It is stored with status `waiting`. Only the seller's own yes on her Silah call
(server/agent_tools.py set_order_status) makes it `accepted` (or `changed`: "only 2"); her no makes it
`declined`. A tap, a form or a call is never a sale. After her yes, the runner who carries her orders
(registry "runner") may be assigned; the runner's page records "picked up" and "handed over".

Two private records per request (server/private_store.py, never the repository, never a log):
- orders/<code>.json   what was asked and every step, with no name and no phone number;
- buyers/<code>.json   the buyer's name, phone and consent, deleted 22 days after the request (purge()) and
  never read again after that day, so nothing is left 30 days after it.
The buyer's page /o/<code> reads only the first. The runner's page reads the second for the orders that
runner carries, so the runner can call the buyer at the handover.
"""

from __future__ import annotations

import logging
import re
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone

from server import private_store

UAE = timezone(timedelta(hours=4))
log = logging.getLogger("silah.orders")
clock = lambda: datetime.now(UAE)  # noqa: E731 - replaced in tests

# Buyers are promised deletion within 30 days. The private bucket keeps a deleted file 7 more days (soft delete), so
# the record goes at 22: 22 + 7, with a day to spare for the next visit that triggers purge_if_due().
KEEP_BUYER_DAYS = 22
KEEP_DRAFT_DAYS = 22
PURGE_EVERY = timedelta(hours=1)
PURGE_WAIT_SECONDS = 1.0
MAX_QUANTITY = 20
MAX_WAITING_PER_SELLER = 50
WAITING_DAYS = 3  # an unanswered request stops holding a place in her queue
# Per seller and network. A hall's Wi-Fi is one network with many real buyers, so a network may hold more than a
# few places, but only while her list is under half full. The other half is kept for networks holding fewer
# than FEW_PER_ORIGIN, so one or two busy or hostile networks cannot shut everyone else out (it would take
# at least six).
MAX_WAITING_PER_ORIGIN = 25
FEW_PER_ORIGIN = 5
MAX_WAITING_PER_VISITOR = 3  # per seller: one submitter can never fill her queue
MIN_VIEW_SECONDS = 30  # the visitor must have opened her shop at least this long before the request
NEW_VISITOR_HOURLY = 20  # per seller and network: waiting requests in an hour from visitors first seen within the hour
ORDER_CODE = re.compile(r"^S\d\d-[2-9A-HJ-NP-Z]{6}$")
SELLER_CODE = re.compile(r"^S-\d\d$")
RUNNER_CODE = re.compile(r"^R-\d\d$")
STATUSES = ("waiting", "accepted", "changed", "declined")
ANSWERS = ("accepted", "changed", "declined")
TOWNS = ("liwa", "madinat_zayed", "ghayathi", "ruwais", "mirfa", "sila", "abu_dhabi", "elsewhere")
PHONE = re.compile(r"^\+?[0-9]{8,15}$")


# One instance: a check and the write that follows it must not interleave. One lock per seller, so slow
# storage for one seller never holds up another (at most 100 sellers: S-00 to S-99).
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _seller_lock(prefix: str) -> threading.Lock:
    """The lock for a seller, from her code (S-91) or the start of one of her order codes (S91-...)."""
    key = prefix.replace("-", "")[:3]
    with _locks_guard:
        return _locks.setdefault(key, threading.Lock())


class OrderError(Exception):
    """The request cannot be stored or changed; .reason is a short machine word for the page or the tool."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def now_iso() -> str:
    return clock().astimezone(UAE).replace(microsecond=0).isoformat()


def _plain_digits(text: str) -> str:
    return "".join(str(unicodedata.digit(c)) if unicodedata.digit(c, None) is not None else c for c in text)


def clean_phone(raw: str | None) -> str | None:
    """A phone number as the buyer typed it, in any digits, to +<digits>; a UAE 05 number becomes +9715."""
    text = re.sub(r"[\s\-().]", "", _plain_digits(raw or ""))
    if text.startswith("00"):
        text = "+" + text[2:]
    if re.fullmatch(r"05[0-9]{8}", text):
        text = "+971" + text[1:]
    if not PHONE.match(text):
        return None
    return text if text.startswith("+") else "+" + text


def clean_name(raw: str | None) -> str | None:
    name = " ".join((raw or "").split())[:40]
    if not name or re.search(r"\d{3,}", _plain_digits(name)):
        return None
    return name


def clean_note(raw: str | None, limit: int = 80) -> str | None:
    """A short free text (the pickup time she said): no digit runs that could be a phone number."""
    text = " ".join(_plain_digits(raw or "").split())[:limit]
    text = re.sub(r"\+?\d[\d\s\-]{6,}\d", "", text).strip()
    return text or None


def _order_name(code: str) -> str:
    return f"orders/{code}.json"


def _buyer_name(code: str) -> str:
    return f"buyers/{code}.json"


def get(code: str) -> dict | None:
    if not ORDER_CODE.match(code or ""):
        return None
    return private_store.get(_order_name(code))


def buyer(code: str) -> dict | None:
    if not ORDER_CODE.match(code or ""):
        return None
    record = private_store.get(_buyer_name(code))
    return None if record is None or _expired(record, clock()) else record


def _expired(record: dict, now: datetime) -> bool:
    try:
        return datetime.fromisoformat(record.get("delete_after", "")) <= now
    except ValueError:
        return True  # an unreadable date is deleted, never kept


_final: dict[str, dict] = {}  # finished orders never change again: read each once


def all_orders(seller_code: str | None = None) -> list[dict]:
    from concurrent.futures import ThreadPoolExecutor

    start = f"orders/{seller_code.replace('-', '')}-" if seller_code else "orders/"
    names = [n for n in private_store.names("orders") if n.startswith(start)]
    with ThreadPoolExecutor(16) as pool:
        fresh = dict(zip(todo := [n for n in names if n not in _final], pool.map(private_store.get, todo)))
    for n, r in fresh.items():
        if r and (r["status"] == "declined" or r.get("handed_over_at")):
            _final[n] = r
    out = [r for r in (_final.get(n) or fresh.get(n) for n in names) if r]
    return sorted(out, key=lambda r: (r["created_at"], r.get("seq", 0)))


def _step(record: dict, step: str, by: str) -> None:
    record.setdefault("history", []).append({"step": step, "at": now_iso(), "by": by})


def create(*, code: str, seller_code: str, sticker: str, product: dict, quantity: int, name: str, phone: str,
           deliver_to: str, consent: bool, fixture: bool, visitor: str | None = None,
           origin: str | None = None) -> dict:
    """Store a buyer's request as `waiting`. Raises OrderError with a reason the form can show."""
    if not ORDER_CODE.match(code or "") or not code.startswith(seller_code.replace("-", "") + "-"):
        raise OrderError("bad_code")
    if consent is not True:
        raise OrderError("consent")
    if not isinstance(quantity, int) or not 1 <= quantity <= MAX_QUANTITY:
        raise OrderError("quantity")
    clean = clean_name(name)
    if clean is None:
        raise OrderError("name")
    number = clean_phone(phone)
    if number is None:
        raise OrderError("phone")
    if deliver_to not in TOWNS:
        raise OrderError("deliver_to")
    if not visitor:
        raise OrderError("wait")
    first_seen = viewed_shop(visitor, seller_code)  # read before the lock: it may list every event
    if first_seen is None:
        raise OrderError("wait")
    with _seller_lock(seller_code):
        return _store(code, seller_code, sticker, product, quantity, clean, number, deliver_to, fixture, visitor,
                      origin, first_seen)


def _store(code: str, seller_code: str, sticker: str, product: dict, quantity: int, clean: str, number: str,
           deliver_to: str, fixture: bool, visitor: str, origin: str | None, first_seen: datetime) -> dict:
    """The part of create() that must not interleave: check her list, then write. Called with her lock held."""
    if get(code) is not None:
        raise OrderError("bad_code")
    waiting = waiting_for(seller_code)
    held = sum(1 for o in waiting if o.get("origin") == origin)  # no known network counts as one network
    if held >= MAX_WAITING_PER_ORIGIN or (held >= FEW_PER_ORIGIN and len(waiting) >= MAX_WAITING_PER_SELLER // 2):
        raise OrderError("busy")
    if sum(1 for o in waiting if o.get("visitor") == visitor) >= MAX_WAITING_PER_VISITOR:
        raise OrderError("too_many")
    if len(waiting) >= MAX_WAITING_PER_SELLER:
        raise OrderError("busy")
    hour_ago = clock() - timedelta(hours=1)
    new_visitor = first_seen > hour_ago
    # Fresh identities are limited per network origin (a keyed hash of the address), not in one shared
    # per-seller bucket, so one sender of fresh cookies cannot lock new buyers on other networks out.
    if new_visitor and sum(1 for o in waiting if o.get("new_visitor") and o.get("origin") == origin
                           and datetime.fromisoformat(o["created_at"]) > hour_ago) >= NEW_VISITOR_HOURLY:
        raise OrderError("busy")
    at = now_iso()
    record = {
        "order_code": code,
        "seller_code": seller_code,
        "sticker": sticker,
        "product_id": product["product_id"],
        "product_names": product.get("names") or {},
        "unit_label": product.get("unit_label") or {},
        "price_value": (product.get("price") or {}).get("value"),
        "quantity": quantity,
        "quantity_accepted": None,
        "deliver_to": deliver_to,
        "status": "waiting",
        "created_at": at,
        "seq": time.time_ns(),  # orders two requests made in the same second
        "answered_at": None,
        "runner_wanted": None,
        "runner": None,
        "pickup_note": None,
        "picked_up_at": None,
        "handed_over_at": None,
        "fixture": bool(fixture),
        "visitor": visitor,  # the signed cookie's random id (docs/CONTRACT.md section 5), never a person's detail
        "new_visitor": new_visitor,
        "origin": origin,  # keyed hash of the network address, never the address; deleted with the order
        "history": [],
    }
    _step(record, "waiting", "buyer")
    delete_after = (clock() + timedelta(days=KEEP_BUYER_DAYS)).astimezone(UAE).replace(microsecond=0).isoformat()
    # The buyer's details first: an order is never stored without the way to reach its buyer.
    private_store.put(_buyer_name(code), {"order_code": code, "name": clean, "phone": number, "consent": True,
                                          "consent_at": at, "delete_after": delete_after})
    private_store.put(_order_name(code), record)
    return record


READ_MAX = 10  # a call reads at most this many requests


def viewed_shop(visitor: str, seller_code: str, now: datetime | None = None) -> datetime | None:
    """When this visitor id was first seen anywhere, if it opened this seller's shop (a scan or a tap event)
    at least MIN_VIEW_SECONDS ago; else None. Fresh cookies minted to dodge the per-visitor cap have no view."""
    from server import events

    now = (now or clock()).astimezone(UAE)
    seen = [e for e in events.all_events() if e.get("visitor") == visitor]
    if not seen:
        return None
    viewed = [datetime.fromisoformat(e["ts"]) for e in seen
              if e["seller_code"] == seller_code and e["type"] in ("scan", "tap")]
    if not viewed or min(viewed) > now - timedelta(seconds=MIN_VIEW_SECONDS):
        return None
    return min(datetime.fromisoformat(e["ts"]) for e in seen)


def is_waiting(o: dict, now: datetime | None = None) -> bool:
    """Waiting for her answer and not older than WAITING_DAYS."""
    return o["status"] == "waiting" and datetime.fromisoformat(o["created_at"]) > (now or clock()) - timedelta(days=WAITING_DAYS)


def waiting_for(seller_code: str, limit: int | None = None) -> list[dict]:
    """Her waiting requests. With a limit: each visitor's newest first, then each visitor's next, so many
    requests from one visitor cannot push everyone else's out of her call; then oldest first to read."""
    waiting = [o for o in all_orders(seller_code) if is_waiting(o)]
    if limit is None:
        return waiting
    by_visitor: dict = {}
    for o in sorted(waiting, key=lambda r: (r["created_at"], r.get("seq", 0)), reverse=True):
        by_visitor.setdefault(o.get("visitor"), []).append(o)
    picked, rank = [], 0
    while len(picked) < limit and any(len(v) > rank for v in by_visitor.values()):
        round_ = [v[rank] for v in by_visitor.values() if len(v) > rank]
        picked += sorted(round_, key=lambda r: (r["created_at"], r.get("seq", 0)), reverse=True)
        rank += 1
    return sorted(picked[:limit], key=lambda r: (r["created_at"], r.get("seq", 0)))


def answer(*, seller_code: str, code: str, **said) -> dict:
    """The seller's answer on her call. Only a waiting request of her own changes, and only once."""
    with _seller_lock(seller_code):
        return _answer(seller_code=seller_code, code=code, **said)


def _answer(*, seller_code: str, code: str, status: str, quantity: int | None = None,
            runner_wanted: bool | None = None, pickup_note: str | None = None, runner: str | None = None) -> dict:
    record = get(code)
    if record is None or record["seller_code"] != seller_code:
        raise OrderError("not_found")
    if record["status"] != "waiting":
        same = record["status"] == status and status != "declined" and (
            status == "accepted" or quantity == record.get("quantity_accepted"))
        if same and runner_wanted and not record.get("runner") and not record.get("picked_up_at"):
            # the same answer again, now asking for a runner: add the runner, change nothing she said
            record["runner_wanted"] = True
            record["pickup_note"] = clean_note(pickup_note) or record.get("pickup_note")
            if runner and RUNNER_CODE.match(runner):
                record["runner"] = runner
                _step(record, "runner_assigned", "seller_call")
            private_store.put(_order_name(code), record)
            return record
        raise OrderError("already_answered")
    if status not in ANSWERS:
        raise OrderError("status")
    if status == "changed":
        if not isinstance(quantity, int) or not 1 <= quantity < record["quantity"]:
            raise OrderError("quantity")
        record["quantity_accepted"] = quantity
    elif status == "accepted":
        record["quantity_accepted"] = record["quantity"]
    record["status"] = status
    record["answered_at"] = now_iso()
    _step(record, status, "seller_call")
    if status != "declined":
        record["runner_wanted"] = bool(runner_wanted)
        record["pickup_note"] = clean_note(pickup_note)
        if runner_wanted and runner and RUNNER_CODE.match(runner):
            record["runner"] = runner
            _step(record, "runner_assigned", "seller_call")
    private_store.put(_order_name(code), record)
    return record


RUNNER_STEPS = ("picked_up", "handed_over")


def runner_step(*, runner: str, code: str, step: str) -> dict:
    """A runner's tap on her own pickup: picked up, then handed over. Never anything else."""
    if not ORDER_CODE.match(code or ""):
        raise OrderError("not_found")
    with _seller_lock(code):
        return _runner_step(runner=runner, code=code, step=step)


def _runner_step(*, runner: str, code: str, step: str) -> dict:
    record = get(code)
    if record is None or record.get("runner") != runner:
        raise OrderError("not_found")
    if record["status"] not in ("accepted", "changed"):
        raise OrderError("not_accepted")
    if step == "picked_up":
        if record["picked_up_at"]:
            raise OrderError("done")
        record["picked_up_at"] = now_iso()
    elif step == "handed_over":
        if not record["picked_up_at"]:
            raise OrderError("not_picked_up")
        if record["handed_over_at"]:
            raise OrderError("done")
        record["handed_over_at"] = now_iso()
    else:
        raise OrderError("step")
    _step(record, step, "runner")
    private_store.put(_order_name(code), record)
    return record


def for_runner(runner: str) -> list[dict]:
    return [o for o in all_orders() if o.get("runner") == runner]


def stage(record: dict) -> str:
    """The buyer-facing stage: waiting, accepted, changed, declined, picked_up or handed_over."""
    if record.get("handed_over_at"):
        return "handed_over"
    if record.get("picked_up_at"):
        return "picked_up"
    return record["status"]


def purge(now: datetime | None = None) -> int:
    """Delete every buyer's details past their day, and every phone-line draft older than KEEP_DRAFT_DAYS
    and every hall screen that has ended.
    Returns how many records were deleted. The order record itself holds no personal data."""
    now = (now or clock()).astimezone(UAE)
    deleted = 0
    for name in private_store.names("buyers"):
        if _expired(private_store.get(name) or {}, now):
            private_store.delete(name)
            deleted += 1
    for name in private_store.names("drafts"):
        record = private_store.get(name) or {}
        try:
            made = datetime.fromisoformat(record.get("stored_at", ""))
        except ValueError:
            made = now - timedelta(days=KEEP_DRAFT_DAYS)
        if made + timedelta(days=KEEP_DRAFT_DAYS) <= now:
            private_store.delete(name)
            deleted += 1
    for name in private_store.names("stage"):  # her words on the hall screen: three hours (server/stage.py)
        try:
            over = datetime.fromisoformat((private_store.get(name) or {}).get("expires_at", "")) <= now
        except ValueError:
            over = True
        if over:
            private_store.delete(name)
            deleted += 1
    return deleted


_last_purge: list[datetime] = []
_purge_guard = threading.Lock()


def purge_if_due() -> None:
    """purge(), at most once an hour, when any shop or order page is opened. There is no scheduler, so a visit is
    the clock: details go on the first visit after their day, not only when another buyer orders. Never raises and
    never holds a page for longer than PURGE_WAIT_SECONDS: slow storage must not stop a shop."""
    now = clock()
    with _purge_guard:
        if _last_purge and now - _last_purge[0] < PURGE_EVERY:
            return
        _last_purge[:] = [now]

    def work() -> None:
        try:
            purge(now)
        except Exception as exc:  # noqa: BLE001 - tried again within the hour
            log.warning("old buyer details were not deleted this time (%s)", type(exc).__name__)

    thread = threading.Thread(target=work, name="silah-purge", daemon=True)
    thread.start()
    thread.join(PURGE_WAIT_SECONDS)


def to_contact() -> list[str]:
    """Order codes she said yes to with no runner: she never sees the buyer's number, so the Silah team must reach
    the buyer, as the buyer's page promises. Codes only."""
    return [o["order_code"] for o in all_orders()
            if o["status"] in ("accepted", "changed") and not o.get("runner")]


if __name__ == "__main__":  # python -m server.orders purge | contact   (prints a count or codes, never a value)
    import sys

    if sys.argv[1:] == ["purge"]:
        print(f"PURGE OK deleted={purge()}")
    elif sys.argv[1:] == ["contact"]:
        codes = to_contact()
        print("\n".join(codes + [f"CONTACT OK {len(codes)}"]))
    else:
        print("usage: python -m server.orders purge | contact")
        sys.exit(2)
