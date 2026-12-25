"""The seller's Silah call (docs/PHONE-ROUTE.md P3): who is due a call, and placing one.

A seller with requests waiting is due a call
- within the hour after a new request (the newest waiting request is newer than her last call), or
- at the daily time she chose (registry "call_time", UAE time), once a day, if anything is waiting;
never more than MAX_CALLS_A_DAY calls a day, and never twice within MIN_GAP_MINUTES.

  python -m server.calls due                         # who is due now: seller codes only, never a number
  python -m server.calls place --seller S-01         # prints what it would send; sends NOTHING
  python -m server.calls place --seller S-01 --yes   # places ONE call (costs money: needs Amir's yes)
  python -m server.calls stop --seller S-01          # she asked us to stop: no call to her is due or possible again

The agent records "stop" itself with its stop_calls tool (server/agent_tools.py) during the call; a team member can
also run `stop`, for example after reading a call where the tool failed.

GET /api/agent/calls/due (with the agent key) answers the same list for a scheduler. Placing a call is only
ever this command with --yes and SILAH_CALLS_LIVE=1: the outbound request goes to ElevenLabs
(/v1/convai/twilio/outbound-call, as the Saqi line's phone/call.py does) with her seller code and the call's
purpose as dynamic variables. `watch` places the same call by itself when an order arrives, for the sellers named to it;
it runs on a teammate's laptop because the ElevenLabs key never goes to the cloud (docs/CALLBACK-TEST.md). Her number is read from the private registry for that one request, and is
never printed, logged or written anywhere. Each call is noted (time only) in calls/<seller>.json.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from server import call_token, orders, private_store, registry

UAE = timezone(timedelta(hours=4))
MAX_CALLS_A_DAY = 3
MIN_GAP_MINUTES = 45
NEW_REQUEST_WINDOW = timedelta(hours=1)
AWAKE = ("08:00", "21:00")  # UAE time: `watch` never rings her outside these hours; a night order waits for the morning
WATCH_SECONDS = 5
TRY_AGAIN = timedelta(minutes=5)  # after a call that could not be placed
API = "https://api.elevenlabs.io/v1/convai/twilio/outbound-call"


def stop(seller: str, now: datetime | None = None, by: str = "team") -> None:
    """She asked not to be called again: no call is due and none can be placed, whatever the registry says.
    `by`: "team" (the command below) or "call" (the agent's stop_calls tool, during the call she asked on)."""
    at = (now or datetime.now(UAE)).astimezone(UAE).replace(microsecond=0).isoformat()
    _change(seller, lambda log: {**log, "stopped_at": log.get("stopped_at") or at,
                                 "stopped_by": log.get("stopped_by") or by})


def _name(seller: str) -> str:
    return f"calls/{seller}.json"


def _log(seller: str) -> dict:
    return private_store.get(_name(seller)) or _empty(seller)


def _empty(seller: str) -> dict:
    return {"seller_code": seller, "calls": []}


def _change(seller: str, change) -> None:
    """Every change to her call log starts from the log as it is stored now, so a call noted by one process never
    wipes out the "stop" another has just written."""
    private_store.update(_name(seller), lambda log: change(log or _empty(seller)))


def due(now: datetime | None = None, *, sellers: list[str] | None = None, window: timedelta = NEW_REQUEST_WINDOW) -> list[dict]:
    """[{seller_code, reason, waiting}] for every seller due a call now. Reason: new_request or daily."""
    now = (now or datetime.now(UAE)).astimezone(UAE)
    by_seller: dict[str, list[dict]] = {}
    for o in orders.all_orders() if sellers is None else [o for s in sellers for o in orders.all_orders(s)]:
        if orders.is_waiting(o, now):
            by_seller.setdefault(o["seller_code"], []).append(o)
    out = []
    for seller, waiting in sorted(by_seller.items()):
        record = _log(seller)
        if record.get("stopped_at"):
            continue
        calls = [datetime.fromisoformat(c) for c in record["calls"]]
        today = [c for c in calls if c.date() == now.date()]
        last = max(calls) if calls else None
        if len(today) >= MAX_CALLS_A_DAY or (last and now - last < timedelta(minutes=MIN_GAP_MINUTES)):
            continue
        newest = max(datetime.fromisoformat(o["created_at"]) for o in waiting)
        reason = None
        if now - newest <= window and (last is None or newest > last):
            reason = "new_request"
        else:
            hhmm = str(registry.call_time_for(seller) or "").zfill(5)  # "8:00" as a person writes it is 08:00
            if len(hhmm) == 5 and hhmm[2] == ":" and now.strftime("%H:%M") >= hhmm and not today:
                reason = "daily"
        if reason:
            out.append({"seller_code": seller, "reason": reason, "waiting": len(waiting)})
    return out


def note_call(seller: str, now: datetime | None = None) -> None:
    at = (now or datetime.now(UAE)).astimezone(UAE).replace(microsecond=0).isoformat()
    _change(seller, lambda log: {**log, "calls": (log["calls"] + [at])[-50:]})


def _claim(seller: str, now: datetime | None = None) -> bool:
    """Take this call for ourselves before it is placed, so two watchers can never ring her twice. The limits are read
    again inside the write. It is kept apart from "calls": the buyer's page shows only calls that were placed."""
    now = (now or datetime.now(UAE)).astimezone(UAE).replace(microsecond=0)
    mine = False

    def take(log: dict | None) -> dict:
        nonlocal mine
        log = log or _empty(seller)
        calls = [datetime.fromisoformat(c) for c in log["calls"]]
        recent = calls + ([datetime.fromisoformat(log["claimed_at"])] if log.get("claimed_at") else [])
        mine = not (log.get("stopped_at") or sum(c.date() == now.date() for c in calls) >= MAX_CALLS_A_DAY
                    or any(now - c < timedelta(minutes=MIN_GAP_MINUTES) for c in recent))
        return {**log, "claimed_at": now.isoformat()} if mine else log

    private_store.update(_name(seller), take)
    return mine


def _give_back(seller: str) -> None:
    try:
        _change(seller, lambda log: {k: v for k, v in log.items() if k != "claimed_at"})
    except private_store.StoreUnavailable:
        pass  # the claim runs out by itself after MIN_GAP_MINUTES


def last_call_for(record: dict) -> str | None:
    """When Silah last called this seller after this order was sent and before her answer, for the buyer's page. None: no such call, or the
    log cannot be read. The page then shows no time, never a guess."""
    try:
        calls = _log(record["seller_code"])["calls"]
    except private_store.StoreUnavailable:
        return None
    sent, answered = record["created_at"], record.get("answered_at")
    return max((c for c in calls if c >= sent and (not answered or c <= answered)), default=None)


def request_body(seller: str, number: str, purpose: str = "orders") -> dict:
    return {
        "agent_id": os.environ.get("SILAH_AGENT_ID", ""),
        "agent_phone_number_id": os.environ.get("ELEVENLABS_PHONE_NUMBER_ID", ""),
        "to_number": number,
        "conversation_initiation_client_data": {"dynamic_variables": {
            "seller_code": seller, "call_purpose": purpose, "call_token": call_token.mint(seller, purpose)}},
    }


def send(body: dict) -> dict:  # replaced in tests; the one place a call leaves this service
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST",
                                 headers={"xi-api-key": key, "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


def place(seller: str, *, yes: bool, purpose: str = "orders", claim: bool = False) -> tuple[bool, str]:
    """Place one call to her. Returns (sent, message); the message never holds her number. claim: nobody asked for this
    call by hand, so it is placed only within her limits and only once."""
    if not orders.SELLER_CODE.match(seller or ""):
        return False, "CALL FAIL: --seller must look like S-01"
    if purpose not in ("orders", "shop", "morning"):
        return False, "CALL FAIL: purpose must be orders, shop or morning"
    if _log(seller).get("stopped_at"):
        return False, "CALL FAIL: she asked not to be called again"
    number = registry.call_number_for(seller)
    if not number or not orders.PHONE.match(number) or not number.startswith("+"):
        return False, "CALL FAIL: no number for this seller in the private registry"
    if not yes or os.environ.get("SILAH_CALLS_LIVE") != "1":
        return False, f"CALL NOT SENT: would call {seller} ({purpose}); add --yes and SILAH_CALLS_LIVE=1 after Amir's yes"
    if registry.status_for(seller) != "open":
        return False, "CALL FAIL: this seller is not open in the registry"
    for name in ("ELEVENLABS_API_KEY", "SILAH_AGENT_ID", "ELEVENLABS_PHONE_NUMBER_ID", "SILAH_CALL_TOKEN_KEY"):
        if not os.environ.get(name):
            return False, f"CALL FAIL: {name} is not set"
    if claim and not _claim(seller):
        return False, f"CALL NOT SENT: {seller} was called a short while ago, or has had her calls for today"
    try:
        r = send(request_body(seller, number, purpose))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        # refused for certain (4xx): the call was not made. Anything else may still ring her, so the claim stays.
        if claim and isinstance(exc, urllib.error.HTTPError) and exc.code < 500:
            _give_back(seller)
        return False, f"CALL FAIL: {type(exc).__name__}"
    if r.get("success") is False:
        if claim:
            _give_back(seller)
        return False, "CALL FAIL: ElevenLabs refused the call"
    try:
        note_call(seller)
    except private_store.StoreUnavailable as exc:  # the call is already on its way: never report it as not made
        return True, (f"CALL OK seller={seller} conversation={r.get('conversation_id')}, but its time was NOT SAVED "
                      f"({exc}): do not call her again now")
    return True, f"CALL OK seller={seller} conversation={r.get('conversation_id')}"


def awake(now: datetime) -> bool:
    return AWAKE[0] <= now.astimezone(UAE).strftime("%H:%M") < AWAKE[1]


def watch(sellers: list[str], *, yes: bool, dial=None, rounds: int | None = None, sleep=time.sleep, say=print) -> None:
    """Look every few seconds and call each named seller when an order is waiting that she has not been called about.
    Without yes and SILAH_CALLS_LIVE=1 it only says whom it would call. A fault is said and tried again: it never stops."""
    dial = dial or (lambda seller: place(seller, yes=yes, claim=True))
    hold: dict[str, datetime] = {}
    n = 0
    while rounds is None or n < rounds:
        n += 1
        now = orders.clock()
        try:
            for row in due(now, sellers=sellers, window=timedelta(days=orders.WAITING_DAYS)) if awake(now) else []:
                seller = row["seller_code"]
                if now < hold.get(seller, now):
                    continue
                hold[seller] = now + TRY_AGAIN
                say(f"{now:%H:%M:%S} {seller} waiting={row['waiting']}: {dial(seller)[1]}")
        except (private_store.StoreUnavailable, registry.RegistryUnavailable) as exc:
            say(f"{now:%H:%M:%S} WATCH: the orders cannot be read ({exc}), trying again")
        if rounds is None or n < rounds:
            sleep(WATCH_SECONDS)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Silah's calls to sellers")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("due")
    p = sub.add_parser("place")
    p.add_argument("--seller", required=True)
    p.add_argument("--purpose", default="orders")
    p.add_argument("--yes", action="store_true", help="Amir agreed, and she agreed to be called")
    w = sub.add_parser("watch", help="call the named sellers by itself when an order arrives; Ctrl+C stops it")
    w.add_argument("--seller", required=True, action="append", help="only these sellers are ever called")
    w.add_argument("--yes", action="store_true", help="Amir agreed, and each seller agreed to be called")
    s = sub.add_parser("stop")
    s.add_argument("--seller", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "stop":
        if not orders.SELLER_CODE.match(args.seller):
            print("STOP FAIL: --seller must look like S-01")
            return 1
        stop(args.seller)
        print(f"STOP OK {args.seller} will not be called again")
        return 0
    if args.cmd == "due":
        rows = due()
        for row in rows:
            print(f"{row['seller_code']} {row['reason']} waiting={row['waiting']}")
        print(f"DUE OK {len(rows)}")
        return 0
    if args.cmd == "watch":
        if not all(orders.SELLER_CODE.match(x) for x in args.seller):
            print("WATCH FAIL: --seller must look like S-01")
            return 1
        live = args.yes and os.environ.get("SILAH_CALLS_LIVE") == "1"
        print(f"WATCHING {' '.join(args.seller)}: " + ("REAL CALLS ARE ON" if live else "real calls are off") + ". Ctrl+C stops it.", flush=True)
        try:
            watch(args.seller, yes=args.yes, say=lambda line: print(line, flush=True))
        except KeyboardInterrupt:
            print("WATCH STOPPED")
        return 0
    sent, message = place(args.seller, yes=args.yes, purpose=args.purpose)
    print(message)
    return 0 if sent else 1


if __name__ == "__main__":
    sys.exit(main())
