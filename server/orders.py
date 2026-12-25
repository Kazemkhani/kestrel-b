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

import hashlib
import hmac
import logging
import os
import re
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone

from server import cloud, order, private_store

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
ORDER_CODE = re.compile(r"^S\d\d-[2-9A-HJ-NP-Z]{6}\Z", re.ASCII)
SELLER_CODE = re.compile(r"^S-\d\d\Z", re.ASCII)
RUNNER_CODE = re.compile(r"^R-\d\d\Z", re.ASCII)
ANSWERS = ("accepted", "changed", "declined")
TOWNS = ("liwa", "madinat_zayed", "ghayathi", "ruwais", "mirfa", "sila", "abu_dhabi", "elsewhere")
PHONE = re.compile(r"^\+?[0-9]{8,15}\Z")
# How many digits a number has, country code included, for the countries most buyers call from. A number from one of
# them with more or fewer digits cannot ring, so it is refused (12345678 would otherwise be stored as +12345678).
COUNTRY_DIGITS = {
    "1": (11,), "7": (11,), "20": (12,), "44": (11, 12), "63": (12,), "86": (13,), "91": (12,), "92": (12,),
    "94": (11,), "880": (13,), "966": (11, 12), "965": (11,), "968": (11,), "973": (11,), "974": (11,),
}


# Inside one process a check and the write that follows it must not interleave. One lock per seller, so slow
# storage for one seller never holds up another (at most 100 sellers: S-00 to S-99). Two processes run at once during
# every deploy, so each write is also conditional on what was read (private_store.update and write).
_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def _seller_lock(prefix: str) -> threading.Lock:
    """The lock for a seller, from her code (S-91) or the start of one of her order codes (S91-...)."""
    key = prefix.replace("-", "")[:3]
    with _locks_guard:
        return _locks.setdefault(key, threading.Lock())


class OrderError(Exception):
    """The request cannot be stored or changed; .reason is a short machine word for the page or the tool."""

    def __init__(self, reason: str, record: dict | None = None):
        super().__init__(reason)
        self.reason = reason
        self.record = record  # the order as it stands, when that is the reason


def now_iso() -> str:
    return clock().astimezone(UAE).replace(microsecond=0).isoformat()


def _plain_digits(text: str) -> str:
    return "".join(str(unicodedata.digit(c)) if unicodedata.digit(c, None) is not None else c for c in text)


def clean_phone(raw: str | None) -> str | None:
    """A phone number as the buyer typed it, in any digits, to +<digits>. A UAE mobile number becomes +9715 and eight
    digits however it was typed (05..., 5..., 971 05...); one with a digit missing or too many is refused, because
    this number is the only way to reach the buyer. Any other country's number must be typed with + or 00, and for
    the countries in COUNTRY_DIGITS it must have their number of digits."""
    text = re.sub(r"[\s\-().]", "", _plain_digits(raw or ""))
    if text.startswith("00"):
        text = "+" + text[2:]
    if not PHONE.match(text):
        return None
    digits = text.removeprefix("+")
    local = re.fullmatch(r"(?:9710?|0)(5[0-9]*)", digits) if not text.startswith("+0") else None
    if local is None and re.fullmatch(r"5[0-9]{8}", text):  # typed with no leading 0
        local = re.fullmatch(r"(5[0-9]*)", text)
    if local:
        return "+971" + local.group(1) if len(local.group(1)) == 9 else None
    landline = re.fullmatch(r"(?:0|971)([234679][0-9]{7})", digits)
    if landline:  # a UAE landline, typed with 0 or with 971
        return "+971" + landline.group(1)
    if digits.startswith("971") or not text.startswith("+") or digits.startswith("0"):
        return None  # a UAE number of the wrong shape, or bare digits with no country: it cannot be dialled
    for code in sorted(COUNTRY_DIGITS, key=len, reverse=True):
        if digits.startswith(code):
            return "+" + digits if len(digits) in COUNTRY_DIGITS[code] else None
    return "+" + digits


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


_kept: dict[str, tuple[str | int, dict]] = {}  # order file -> (its version, the order): an unchanged file is read once


def all_orders(seller_code: str | None = None) -> list[dict]:
    from concurrent.futures import ThreadPoolExecutor

    versions = private_store.listing("orders", f"{seller_code.replace('-', '')}-" if seller_code else "")
    todo = [n for n, version in versions.items() if _kept.get(n, (None,))[0] != version]
    if todo:
        with ThreadPoolExecutor(16) as pool:
            for name, (record, version) in zip(todo, pool.map(private_store.read, todo)):
                if record:
                    _kept[name] = (version, record)
                else:
                    _kept.pop(name, None)
    out = [_kept[n][1] for n in versions if n in _kept]
    return sorted(out, key=lambda r: (r["created_at"], r.get("seq", 0)))


def _step(record: dict, step: str, by: str) -> None:
    record.setdefault("history", []).append({"step": step, "at": now_iso(), "by": by})


class _Request:
    """One buyer's request, checked and cleaned. Raises OrderError with a reason the form can show."""

    def __init__(self, *, seller_code: str, product: dict, quantity: int, name: str, phone: str, deliver_to: str,
                 consent: bool, visitor: str | None):
        if consent is not True:
            raise OrderError("consent")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or not 1 <= quantity <= MAX_QUANTITY:
            raise OrderError("quantity")
        self.name, self.phone = clean_name(name), clean_phone(phone)
        if self.name is None:
            raise OrderError("name")
        if self.phone is None:
            raise OrderError("phone")
        if deliver_to not in TOWNS:
            raise OrderError("deliver_to")
        if not visitor:
            raise OrderError("wait")
        self.seller_code, self.product, self.quantity = seller_code, product, quantity
        self.deliver_to, self.visitor = deliver_to, visitor

    def is_order(self, o: dict) -> bool:
        return (o.get("visitor"), o["product_id"], o["quantity"], o["deliver_to"]) == (
            self.visitor, self.product["product_id"], self.quantity, self.deliver_to)

    def is_buyer(self, b: dict) -> bool:
        return (b.get("visitor"), b.get("name"), b.get("phone")) == (self.visitor, self.name, self.phone)

    def another_code(self, code: str) -> str:
        """The code for this request when its form's code already belongs to a different one (she went Back, changed
        something and sent again). Always the same for the same request, so a double tap on it is still one order."""
        key = (os.environ.get("SILAH_VISITOR_KEY") or "dev").encode()
        parts = (code, self.visitor, self.product["product_id"], str(self.quantity), self.name, self.phone, self.deliver_to)
        made = hmac.new(key, "\n".join(parts).encode(), hashlib.sha256).digest()
        return order.code_from(self.seller_code, made)


def _already(asked: _Request, code: str) -> tuple[str, dict | None]:
    """(the code this request is stored under, the order if it is stored already). A code whose file holds another
    request, or another person's, is never touched: this request gets a code of its own."""
    for _ in range(3):
        stored, details = get(code), private_store.get(_buyer_name(code))
        if stored is None and (details is None or asked.is_buyer(details)):
            return code, None
        # The buyer's details may be gone (they are deleted after 22 days): the order alone then decides.
        if stored is not None and asked.is_order(stored) and (details is None or asked.is_buyer(details)):
            return code, stored
        code = asked.another_code(code)
    raise OrderError("bad_code")


def sent_before(*, code: str, seller_code: str, **said) -> dict | None:
    """The order this very form has already made, if it was sent before (a double tap, a lost reply). Else None."""
    if not _own_code(code, seller_code):
        return None
    try:
        asked = _Request(seller_code=seller_code, **said)
    except OrderError:
        return None  # create() says why
    return _already(asked, code)[1]


def _own_code(code: str | None, seller_code: str) -> bool:
    return bool(ORDER_CODE.match(code or "")) and code.startswith(seller_code.replace("-", "") + "-")


def create(**said) -> dict:
    """Store a buyer's request as `waiting` (or return it, if this very request is stored already)."""
    return place(**said)[0]


def place(*, code: str, seller_code: str, sticker: str, fixture: bool, origin: str | None = None, trusted: bool = False,
          **said) -> tuple[dict, bool]:
    """(the order, True if this call made it). Raises OrderError with a reason the form can show. trusted: from our own
    laptop on the sample shop (server/demo.py), which need not have looked at the shop for a while first."""
    from server import events

    if not _own_code(code, seller_code):
        raise OrderError("bad_code")
    asked = _Request(seller_code=seller_code, **said)
    # read before the lock: it may look back through events
    first_seen = clock() - timedelta(days=1) if trusted else viewed_shop(asked.visitor, seller_code)
    if first_seen is None:
        # Remembered from now, so "please wait a moment, then send again" is true even after a restart that forgot
        # her visit. It costs a stranger exactly what opening the shop costs: a request, and the wait.
        events.note_view(asked.visitor, seller_code, clock().astimezone(UAE).isoformat(timespec="seconds"))
        raise OrderError("wait")
    with _seller_lock(seller_code):
        for _ in range(3):
            code, stored = _already(asked, code)
            if stored is not None:
                return stored, False
            try:
                return _store(code, asked, sticker, fixture, origin, first_seen), True
            except cloud.Conflict:  # another process is storing under this code right now: look again
                continue
    raise private_store.StoreUnavailable("busy")


def _store(code: str, asked: _Request, sticker: str, fixture: bool, origin: str | None, first_seen: datetime) -> dict:
    """The part that must not interleave: check her list, then write. Called with her lock held."""
    seller_code, visitor = asked.seller_code, asked.visitor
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
        "product_id": asked.product["product_id"],
        "product_names": asked.product.get("names") or {},
        "unit_label": asked.product.get("unit_label") or {},
        "price_value": (asked.product.get("price") or {}).get("value"),
        "quantity": asked.quantity,
        "quantity_accepted": None,
        "deliver_to": asked.deliver_to,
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
    # The buyer's details first: an order is never stored without the way to reach its buyer. Both files are written
    # only over what was just checked, so two processes can never mix one person's order with another's number.
    details, version = private_store.read(_buyer_name(code))
    if details is not None and not asked.is_buyer(details):
        raise cloud.Conflict("buyers")
    private_store.write(_buyer_name(code), {"order_code": code, "name": asked.name, "phone": asked.phone,
                                            "consent": True, "consent_at": at, "delete_after": delete_after,
                                            "visitor": visitor}, version)
    private_store.write(_order_name(code), record, 0)
    return record


READ_MAX = 10  # a call reads at most this many requests


def viewed_shop(visitor: str, seller_code: str, now: datetime | None = None) -> datetime | None:
    """When this visitor id was first seen anywhere, if it opened this seller's shop (a scan or a tap event)
    at least MIN_VIEW_SECONDS ago; else None. Fresh cookies minted to dodge the per-visitor cap have no view."""
    from server import events

    now = (now or clock()).astimezone(UAE)

    def opened() -> datetime | None:
        """When she first opened this shop, if that is long enough ago."""
        at = events.view(visitor).get(seller_code)
        at = datetime.fromisoformat(at) if at else None
        return at if at and at <= now - timedelta(seconds=MIN_VIEW_SECONDS) else None

    if opened() is None and seller_code not in events.view(visitor):  # a restart forgets who opened what
        events.look_back(lambda: opened() is not None)
    if opened() is None:
        return None
    return datetime.fromisoformat(events.view(visitor)["first"])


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


def drop_waiting(seller_code: str) -> None:
    """Forget the sample seller's orders that nobody answered, with their invented buyers. Never a real seller's."""
    if seller_code != "S-00":
        raise ValueError("only the sample seller's orders may be dropped")
    with _seller_lock(seller_code):
        for o in all_orders(seller_code):
            if o["status"] == "waiting":
                private_store.delete(_order_name(o["order_code"]))
                private_store.delete(_buyer_name(o["order_code"]))


def answer(*, seller_code: str, code: str, **said) -> dict:
    """The seller's answer on her call. Only a waiting request of her own changes, and only once."""
    with _seller_lock(seller_code):
        return _answer(seller_code=seller_code, code=code, **said)


def _answer(*, seller_code: str, code: str, status: str, quantity: int | None = None,
            runner_wanted: bool | None = None, pickup_note: str | None = None, runner: str | None = None) -> dict:
    if not ORDER_CODE.match(code or ""):
        raise OrderError("not_found")
    note = clean_note(pickup_note)
    runner = runner if runner_wanted and runner and RUNNER_CODE.match(runner) else None

    def decide(record: dict | None) -> dict | None:
        """What to store, from the request exactly as it is stored now (asked again if another process wrote first)."""
        if record is None or record["seller_code"] != seller_code:
            raise OrderError("not_found")
        if status not in ANSWERS:
            raise OrderError("status")
        if record["status"] != "waiting":
            return _again(record)
        if not is_waiting(record):  # the buyer's page already says she will not be asked again
            raise OrderError("expired", record)
        if status == "changed":
            if not isinstance(quantity, int) or isinstance(quantity, bool) or not 1 <= quantity < record["quantity"]:
                raise OrderError("quantity")
            record["quantity_accepted"] = quantity
        elif status == "accepted":
            record["quantity_accepted"] = record["quantity"]
        record["status"] = status
        record["answered_at"] = now_iso()
        _step(record, status, "seller_call")
        if status != "declined":
            record["runner_wanted"] = bool(runner_wanted)
            record["pickup_note"] = note
            if runner:
                record["runner"] = runner
                _step(record, "runner_assigned", "seller_call")
        return record

    def _again(record: dict) -> dict:
        """The same answer once more (the reply was lost, or she now wants a runner) is a success and changes nothing
        she said. A different answer is refused, with what stands."""
        if record["status"] != status or (status == "changed" and quantity != record["quantity_accepted"]):
            raise OrderError("already_answered", record)
        if status != "declined" and not record.get("picked_up_at"):
            record["pickup_note"] = note or record.get("pickup_note")
            if runner_wanted and not record.get("runner"):
                record["runner_wanted"] = True
                if runner:
                    record["runner"] = runner
                    _step(record, "runner_assigned", "seller_call")
        return record

    return private_store.update(_order_name(code), decide)


def runner_step(*, runner: str, code: str, step: str) -> dict:
    """A runner's tap on her own pickup: picked up, then handed over. Never anything else."""
    if not ORDER_CODE.match(code or ""):
        raise OrderError("not_found")
    with _seller_lock(code):
        return _runner_step(runner=runner, code=code, step=step)


def _runner_step(*, runner: str, code: str, step: str) -> dict:
    def tap(record: dict | None) -> dict:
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
        return record

    return private_store.update(_order_name(code), tap)


def for_runner(runner: str) -> list[dict]:
    return [o for o in all_orders() if o.get("runner") == runner]


def stage(record: dict) -> str:
    """The buyer-facing stage: waiting, expired (waiting past WAITING_DAYS: she is never read it again), accepted,
    changed, declined, picked_up or handed_over."""
    if record["status"] == "waiting" and not is_waiting(record):
        return "expired"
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
        record, version = private_store.read(name)
        record = record or {}
        try:
            made = datetime.fromisoformat(record.get("stored_at", ""))
        except ValueError:
            made = now - timedelta(days=KEEP_DRAFT_DAYS)
        if made + timedelta(days=KEEP_DRAFT_DAYS) <= now:
            try:
                private_store.delete(name, version)
            except cloud.Conflict:
                continue  # she has just made a new draft
            deleted += 1
    for name in private_store.names("stage"):  # her words on the hall screen: three hours (server/stage.py)
        record, version = private_store.read(name)
        try:
            over = datetime.fromisoformat((record or {}).get("expires_at", "")) <= now
        except ValueError:
            over = True
        if over:
            try:
                private_store.delete(name, version)
            except cloud.Conflict:
                continue  # it has just been opened again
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


def _needs_contact(o: dict) -> bool:
    """The Silah team must reach this buyer: she said no (the agent tells her "we will tell the buyer"), or she said
    yes with no runner to carry it (she never sees the buyer's number). Until a team member marks it done."""
    if o.get("contacted_at"):
        return False
    return o["status"] == "declined" or (o["status"] in ("accepted", "changed") and not o.get("runner"))


def to_contact() -> list[str]:
    """Order codes whose buyer the Silah team has still to reach (_needs_contact), oldest first. Codes only."""
    return [o["order_code"] for o in all_orders() if _needs_contact(o)]


def what_to_say(o: dict) -> str:
    """One line for the team member who calls the buyer: what the seller answered. Never a name or a number."""
    if o["status"] == "declined":
        return "declined: the seller cannot make this order"
    if o["status"] == "changed":
        return f"changed: the seller can make {o['quantity_accepted']} of {o['quantity']}; agree delivery"
    return f"accepted: the seller will make all {o['quantity']}; agree delivery"


def mark_contacted(code: str) -> dict:
    """A team member reached this buyer: the order leaves the contact list. Only an order on that list."""
    if not ORDER_CODE.match(code or ""):
        raise OrderError("not_found")

    def done(record: dict | None) -> dict:
        if record is None:
            raise OrderError("not_found")
        if not _needs_contact(record):
            raise OrderError("not_to_contact")
        record["contacted_at"] = now_iso()
        _step(record, "buyer_contacted", "team")
        return record

    with _seller_lock(code):
        return private_store.update(_order_name(code), done)


if __name__ == "__main__":  # python -m server.orders purge | contact [--details] | contacted <code>
    import sys

    args = sys.argv[1:]
    if args == ["purge"]:
        print(f"PURGE OK deleted={purge()}")
    elif args in (["contact"], ["contact", "--details"]):
        # --details adds the buyer's name and number, for the team member who will call:
        # printed to this terminal only, never stored or logged
        shown = [o for o in all_orders() if _needs_contact(o)]
        for o in shown:
            line = f"{o['order_code']}  {what_to_say(o)}"
            if args[1:]:
                b = buyer(o["order_code"])
                line += f"  {b['name']}  {b['phone']}" if b else "  (the buyer's details are already deleted)"
            print(line)
        print(f"CONTACT OK {len(shown)}")
    elif len(args) == 2 and args[0] == "contacted":
        try:
            mark_contacted(args[1])
            print(f"CONTACTED OK {args[1]}")
        except OrderError as exc:
            print(f"CONTACTED FAIL: {exc.reason}")
            sys.exit(1)
    else:
        print("usage: python -m server.orders purge | contact [--details] | contacted <order code>")
        sys.exit(2)
