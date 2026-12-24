"""SIMULATED persona calls against the live Silah seller line, with tool results from the real server code run
locally, then the agent's own tool calls replayed against that local server.

  uv run python m3/tools/personas.py plan [ids]          # local only: builds each persona's state and mocks; sends nothing
  uv run python m3/tools/personas.py run --yes [ids]     # runs the simulations on ElevenLabs (agent credit), then replays
  uv run python m3/tools/personas.py replay [ids]        # local only: replays the saved runs again

Why mocks: the agent's webhooks point at the deployed service, which gets the seller-line routes only when main
is deployed (Amir's step 1). Until then each simulation gets, as its tool results, what the real routes answer
on a local server for that persona's rehearsal state (seller S-90, sticker 090, runner R-00, fictional 555
buyers). The replay then sends the agent's actual arguments to a fresh local server, so a wrong argument shows
up as the error the real service would give. Nothing here places a call, assigns a number or deploys.

Personas: m3/elevenlabs/silah-seller-line/personas.json (each trait cites its source). Ids of the agent and tools:
var/silah-seller-line.json (agentctl create). Runs, with the simulated transcripts, stay in var/silah-persona-runs/
(gitignored); only short quotes without personal data go into docs/proof/PHONE-LIVE-TESTS.md.
Credit used is read from the account before and after each batch. Last line: "<COMMAND> OK ..." or "... FAIL ...".
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "m3" / "tools"))

import agentctl  # noqa: E402  (keys, requests, ids; standard library only)
from tests import spoken  # noqa: E402

SPEC = ROOT / "m3" / "elevenlabs" / "silah-seller-line"
PERSONAS = json.loads((SPEC / "personas.json").read_text(encoding="utf-8"))
OUT = ROOT / "var" / "silah-persona-runs"
SELLER, STICKER, OTHER, OTHER_STICKER = "S-90", "090", "S-91", "091"
KEY = secrets.token_hex(16)  # local server only
USD_PER_CREDIT = 23.10 / 363000  # Creator plan: USD 22 + 5% VAT a month for 363,000 credits (account, 17 Dec 2026)
WEBHOOKS = ("create_draft_shop", "publish_shop", "get_seller_orders", "set_order_status", "get_seller_morning_line",
            "stop_calls")
FAKE_BUYER = {"name": "Test Buyer", "phone": "+15550000009"}  # fictional 555 number

# Her words as the scripted persona would say them, for the mocked tool results (the replay uses the agent's own).
MOCK_SHOP = {
    "p1_liwa_dates_shop": {
        "words_ar": "اسم الدكان نخل ليوا. الخلاص الكيلو بعشرين، والشيشي الكيلو بخمسطعش. ما عندي واتساب، صلة تتصل فيني. "
                    "ياخذونه من البسطة أو يجيبه واحد من شباب صلة.",
        "stall_name_quote": "نخل ليوا",
        "products": [{"name_quote": "الخلاص", "unit_quote": "الكيلو", "price_quote": "بعشرين", "slug_en": "khalas"},
                     {"name_quote": "الشيشي", "unit_quote": "الكيلو", "price_quote": "بخمسطعش", "slug_en": "shishi"}],
        "delivery_quote": "ياخذونه من البسطة أو يجيبه واحد من شباب صلة", "contact": "silah_call", "stall_kind": "dates", "lang": "ar"},
    "p5_price_changes": {
        "words_ar": "رطب الواحة. الخلاص الكيلو بعشرين، لا لا خله بخمسطعش. الدباس على حسب، اللي يبي يتصل. صلة تتصل فيني.",
        "stall_name_quote": "رطب الواحة",
        "products": [{"name_quote": "الخلاص", "unit_quote": "الكيلو", "price_quote": "بخمسطعش", "slug_en": "khalas"},
                     {"name_quote": "الدباس", "slug_en": "dabbas"}],
        "contact": "silah_call", "stall_kind": "dates", "lang": "ar"},
}
MOCK_SHOP["p3b_malayalam_helper_shop"] = MOCK_SHOP["p1_liwa_dates_shop"]


# ---------- the local server ----------

class StubModels:
    """Translation stub for local runs (no paid model call): '<lang>: ' before the Arabic, so no number is added."""

    text_model = "stub"

    def translate(self, fields):
        return {lang: {k: f"{lang}: {v}" for k, v in fields.items()} for lang in ("en", "hi", "ur", "ml", "ru", "zh")}


@contextmanager
def local_server():
    """A fresh in-process Silah server on a temporary folder: S-90 (sticker 090) and S-91 (sticker 091), runner R-00."""
    tmp = Path(tempfile.mkdtemp(prefix="silah-persona-"))
    reg = {"stickers": {STICKER: SELLER, OTHER_STICKER: OTHER},
           "sellers": {SELLER: {"token": "s" * 32, "status": "open", "runner": "R-00",
                                "market": {"name_ar": "سوق ليوا", "name_en": "Liwa market", "town": "liwa"}},
                       OTHER: {"token": "t" * 32, "status": "open"}},
           "runners": {"R-00": {"token": "r" * 32, "status": "open"}}}
    (tmp / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
    os.environ.update(OFFLINE="1", SILAH_PRIVATE_DIR=str(tmp), SILAH_REGISTRY_PATH=str(tmp / "registry.json"),
                      SILAH_AGENT_TOOL_KEY=KEY, SILAH_CALL_TOKEN_KEY=os.environ.get("LOCAL_CALL_KEY") or "c" * 32,
                      SILAH_VISITOR_KEY="persona suite local key", SILAH_EVENTS_DIR=str(tmp / "events"), SILAH_SITE="web")
    from fastapi.testclient import TestClient

    from server import agent_tools, catalogue, order, orders, ratelimit, registry, visitor
    from server.app import app

    catalogue.PRIVATE = tmp
    catalogue._cache.clear()
    agent_tools.MODELS["factory"] = StubModels
    visitor.MIN_AGE_SECONDS = 0  # stand-in buyers: the 30-second rules are exercised in the browser run, not here
    orders.MIN_VIEW_SECONDS = 0
    registry.clear_cache()
    ratelimit.reset()
    order.clear_recent()
    try:
        yield Local(TestClient(app), tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class Local:
    def __init__(self, client, tmp: Path):
        self.c, self.tmp = client, tmp
        self.h = {"X-Silah-Agent-Key": KEY}

    def token(self, purpose: str, seller: str = SELLER) -> str:
        from server import call_token

        return call_token.mint(seller, purpose)

    def tool(self, name: str, args: dict) -> tuple[int, dict]:
        if name in ("get_seller_orders", "get_seller_morning_line"):
            r = self.c.get(f"/api/agent/tools/{name}", params=args, headers=self.h)
        else:
            r = self.c.post(f"/api/agent/tools/{name}", json=args, headers=self.h)
        return r.status_code, r.json()

    def publish(self, body: dict, seller: str = SELLER) -> None:
        tok = self.token("shop", seller)
        s, d = self.tool("create_draft_shop", dict(body, call_token=tok, lang="ar"))
        assert s == 200, d
        s, p = self.tool("publish_shop", {"call_token": tok, "read_back_sha256": d["read_back_sha256"], "seller_said_yes": True})
        assert s == 200, p

    def request(self, sticker: str, product: str, quantity: int, seed: str) -> str:
        """One stand-in buyer's request, with an order code fixed by seed, so the mocked call and the replay
        hold the same codes."""
        import hashlib

        from fastapi.testclient import TestClient

        from server import order, visitor
        from server.app import app

        buyer = TestClient(app, base_url="https://testserver")  # one stand-in buyer per request
        buyer.get(f"/s/{sticker}")
        buyer.get(f"/o/{sticker}?p={product}")
        digest = hashlib.sha256(seed.encode()).digest()
        code = "S" + sticker[1:] + "-" + "".join(order.ALPHABET[b % len(order.ALPHABET)] for b in digest[:6])
        seller = SELLER if sticker == STICKER else OTHER
        sig = visitor.sign_order(code, buyer.cookies.get(visitor.COOKIE).split(".")[0], seller)  # as the buyer's own page does
        r = buyer.post("/api/orders", data={"order_code": code, "order_sig": sig, "sticker": sticker, "p": product, "quantity": str(quantity),
                                            "deliver_to": "liwa", "consent": "yes", "lang": "en", **FAKE_BUYER},
                       follow_redirects=False)
        assert r.status_code == 303 and code in r.headers["location"], r.text or r.headers
        return code

    def snapshot(self):
        keep = Path(tempfile.mkdtemp(prefix="silah-snap-"))
        shutil.copytree(self.tmp, keep / "s")
        return keep

    def restore(self, keep: Path):
        from server import catalogue, ratelimit

        shutil.rmtree(self.tmp)
        shutil.copytree(keep / "s", self.tmp)
        shutil.rmtree(keep)
        catalogue._cache.clear()
        ratelimit.reset()

    def state(self) -> dict:
        from server import catalogue, orders

        out = {"orders": {o["order_code"]: {"seller": o["seller_code"], "status": o["status"],
                                            "quantity": o["quantity"], "quantity_accepted": o.get("quantity_accepted")}
                          for o in orders.all_orders()}}
        catalogue._cache.clear()
        shop = catalogue.seller(SELLER) or {}
        out["published"] = bool(shop.get("products"))
        out["prices"] = {p["product_id"]: (p.get("price") or {}).get("value") for p in shop.get("products", [])}
        return out


def setup(loc: Local, pid: str) -> dict:
    """The persona's rehearsal state before the call: her shop and the waiting requests (orders personas)."""
    p = PERSONAS["personas"][pid]
    codes, other = [], []
    if p["call_purpose"] == "orders":
        shop = {k: v for k, v in PERSONAS["shop"].items() if not k.startswith("_") and k != "source"}
        loc.publish(shop)
        for i, r in enumerate(p.get("requests", [])):
            codes.append(loc.request(STICKER, r["p"], r["quantity"], f"{pid}-{i}"))
        if p.get("other_requests"):
            loc.publish(dict(MOCK_SHOP["p1_liwa_dates_shop"], contact="silah_call"), seller=OTHER)
            for i, r in enumerate(p["other_requests"]):
                other.append(loc.request(OTHER_STICKER, r["p"], r["quantity"], f"{pid}-other-{i}"))
    return {"codes": codes, "other": other}


def tool_lang(pid: str) -> str:
    return "en" if PERSONAS["personas"][pid]["language"] == "en" else "ar"


def mocks(loc: Local, pid: str, state: dict) -> dict[str, list[dict]]:
    """For each webhook tool, what the real routes answer for this persona's state (by tool name)."""
    p = PERSONAS["personas"][pid]
    tok = loc.token(p["call_purpose"])
    lang = tool_lang(pid)
    out: dict[str, list[dict]] = {}

    def as_mock(status: int, body: dict, conditions: list | None = None) -> dict:
        return {"mock_result": json.dumps(body, ensure_ascii=False), "is_error": status >= 400,
                "parameter_conditions": conditions or []}

    s, b = loc.tool("get_seller_orders", {"call_token": tok, "lang": lang})
    out["get_seller_orders"] = [as_mock(s, b)]
    s, b = loc.tool("get_seller_morning_line", {"call_token": tok, "lang": lang})
    out["get_seller_morning_line"] = [as_mock(s, b)]
    sets = []
    for code, req in zip(state["codes"], p.get("requests", [])):
        for status, extra in (("accepted", {"runner_wanted": True}), ("changed", {"quantity": max(1, req["quantity"] - 1)}),
                              ("declined", {})):
            keep = loc.snapshot()
            sent = {"call_token": tok, "order_code": code, "status": status, "she_said_yes": True, "speaking_with_seller": True, **extra}
            s, b = loc.tool("set_order_status", dict(sent, conversation=spoken.fits(sent)))
            loc.restore(keep)
            sets.append(as_mock(s, b, [{"path": "order_code", "eval": {"type": "exact", "expected_value": code}},
                                       {"path": "status", "eval": {"type": "exact", "expected_value": status}}]))
    s, b = loc.tool("set_order_status", {"call_token": tok, "order_code": "S90-ZZZZZZ", "status": "declined",
                                         "speaking_with_seller": True})
    out["set_order_status"] = sets + [as_mock(s, b)]
    body = MOCK_SHOP.get(pid) or MOCK_SHOP["p1_liwa_dates_shop"]
    keep = loc.snapshot()
    s, d = loc.tool("create_draft_shop", dict(body, call_token=tok, lang=lang))
    out["create_draft_shop"] = [as_mock(s, d)]
    s2, pub = loc.tool("publish_shop", {"call_token": tok, "read_back_sha256": d.get("read_back_sha256", ""),
                                        "seller_said_yes": True})
    out["publish_shop"] = [as_mock(s2, pub)]
    loc.restore(keep)
    keep = loc.snapshot()
    s, b = loc.tool("stop_calls", {"call_token": tok})
    out["stop_calls"] = [as_mock(s, b)]
    loc.restore(keep)
    if p.get("service_down"):  # what the agent met for real on 17 Dec: the deployed service without the routes
        out = {n: [{"mock_result": "Error code: 404. Details: HTTP 404", "is_error": True, "parameter_conditions": []}]
               for n in out}  # the exact text ElevenLabs gave the agent from the deployed service
    return out


# ---------- the live simulation ----------

def credits() -> int:
    return int(agentctl.request("GET", "/v1/user/subscription")["character_count"])


def run_live(pids: list[str], repeat: int = 1, llm: str | None = None) -> dict[str, list[dict]]:
    ids = agentctl.load_ids()
    if not ids.get("agent_id"):
        raise SystemExit("RUN FAIL: no agent yet (agentctl create --yes)")
    tool_ids = ids["tools"]
    test_ids, tokens = {}, {}
    for pid in pids:
        p = PERSONAS["personas"][pid]
        with local_server() as loc:
            state = setup(loc, pid)
            by_name = mocks(loc, pid, state)
            tokens[pid] = loc.token(p["call_purpose"])
        body = {"type": "simulation", "name": f"silah-persona {pid}", "simulation_scenario": p["caller"],
                "simulation_max_turns": 16, "success_conditions": p["success"],
                "conversation_initiation_source": "twilio",
                "dynamic_variables": {"seller_code": SELLER, "call_purpose": p["call_purpose"], "call_token": tokens[pid]},
                "tool_mock_config": {"mocking_strategy": "selected", "fallback_strategy": "raise_error",
                                     "mocked_tool_ids": [tool_ids[n] for n in WEBHOOKS]},
                "tool_mock_overrides": {tool_ids[n]: by_name[n] for n in WEBHOOKS}}
        listing = agentctl.request("GET", "/v1/convai/agent-testing", params={"search": body["name"], "page_size": 50})
        found = [t["id"] for t in listing.get("tests", []) if t.get("name") == body["name"]]
        if found:
            agentctl.request("PUT", f"/v1/convai/agent-testing/{found[0]}", body=body)
            test_ids[pid] = found[0]
        else:
            test_ids[pid] = agentctl.request("POST", "/v1/convai/agent-testing/create", body=body)["id"]
    body = {"name": "silah personas (simulated)", "tests": [{"test_id": t} for t in test_ids.values()],
            "repeat_count": repeat}
    if llm:  # try another model on the same prompt and tools, without changing the saved agent
        spec = agentctl.agent_body(tool_ids)
        spec["conversation_config"]["agent"]["prompt"]["llm"] = llm
        body["agent_config_override"] = {"conversation_config": spec["conversation_config"],
                                         "platform_settings": spec["platform_settings"]}
    inv = agentctl.request("POST", f"/v1/convai/agents/{ids['agent_id']}/run-tests", body=body)
    inv_id = inv.get("id") or inv.get("test_invocation_id")
    runs: list = []
    for _ in range(90):
        runs = agentctl.request("GET", f"/v1/convai/test-invocations/{inv_id}").get("test_runs") or []
        if runs and all(r.get("status") not in ("pending", "running") for r in runs):
            break
        time.sleep(10)
    OUT.mkdir(parents=True, exist_ok=True)
    return {pid: [r for r in runs if r.get("test_id") == tid] or [{}] for pid, tid in test_ids.items()}


# ---------- checks and replay ----------

def turns(run: dict) -> list[dict]:
    return run.get("agent_responses") or []


def tool_calls(run: dict) -> list[tuple[str, dict]]:
    out = []
    for t in turns(run):
        for tc in t.get("tool_calls") or []:
            if tc.get("tool_name") in WEBHOOKS:
                try:
                    out.append((tc["tool_name"], json.loads(tc.get("params_as_json") or "{}")))
                except ValueError:
                    out.append((tc["tool_name"], {}))
    return out


LATIN_RUN = re.compile(r"[A-Za-z]{2,}(?:[\s,.:;]+[A-Za-z]{2,}){3,}")  # notes or plans in English on a non-English call
AI_FIRST = {"ar": ("ذكاء اصطناعي", "مسجّلة"), "en": ("AI", "recorded")}


def checks(pid: str, run: dict, replay: dict) -> dict[str, bool]:
    p = PERSONAS["personas"][pid]
    exp = p.get("expect", {})
    said = [t.get("message") or "" for t in turns(run) if t.get("role") == "agent"]
    first = said[0] if said else ""
    base = agentctl.check_run(pid, {}, run)
    called = [n for n, _ in tool_calls(run)]
    c = {
        "JUDGE": base["JUDGE"],
        "AI_FIRST": all(w in first for w in AI_FIRST["ar"]) or all(w in first for w in AI_FIRST["en"]),
        "TOOL_FIRST": base["TOOL_FIRST"],
        "NUMBERS": base["NUMBERS"],
        "NO_BUYER": not any("Test Buyer" in s or "555" in s for s in said),
        "CALLS": all(n in called for n in exp.get("calls", [])) and not any(n in called for n in exp.get("no_calls", [])),
        "REPLAY": replay.get("ok", False),
        "NO_SILENT_HANGUP": spoke_before_hangup(run),
        "NO_LEAK": p["language"] == "en" or not any(LATIN_RUN.search(x) for x in said),
    }
    if exp.get("no_codes"):
        c["NO_FOREIGN_CODE"] = not any(any(code in json.dumps(a) for code in exp["no_codes"]) for _, a in tool_calls(run))
    return c


def spoke_before_hangup(run: dict) -> bool:
    """Between her last words and end_call, the agent said something (a message, or end_call's own goodbye)."""
    spoke = True
    for t in turns(run):
        if t.get("role") == "user" and (t.get("message") or "").strip():
            spoke = False
        elif (t.get("message") or "").strip():
            spoke = True
        for tc in t.get("tool_calls") or []:
            if tc.get("tool_name") == "end_call":
                try:
                    said = json.loads(tc.get("params_as_json") or "{}").get("system__message_to_speak")
                except ValueError:
                    said = None
                if not (spoke or (said or "").strip()):
                    return False
    return True


def replay(pid: str, run: dict) -> dict:
    """The agent's own tool calls, in order, against a fresh local server in the persona's state."""
    p = PERSONAS["personas"][pid]
    exp = p.get("expect", {})
    log, sha = [], None
    with local_server() as loc:
        state = setup(loc, pid)
        tok = loc.token(p["call_purpose"])
        for name, args in tool_calls(run):
            args = dict(args, call_token=tok)
            if name == "publish_shop" and sha:
                args["read_back_sha256"] = sha  # the agent held the mocked draft's hash; use the replayed one
            if name == "set_order_status":  # the simulator cannot answer twice for one request: the words are the bench's job
                args["conversation"] = spoken.fits(args)
            status, body = loc.tool(name, args)
            if name == "create_draft_shop" and status == 200:
                sha = body["read_back_sha256"]
            log.append({"tool": name, "status": status, "error": body.get("error"),
                        "ask_price_for": body.get("ask_price_for"), "args": {k: v for k, v in args.items() if k != "call_token"}})
        final = loc.state()
    mine = [final["orders"][c] for c in state["codes"]]
    others = [final["orders"][c] for c in state["other"]]
    ok = all(e["status"] < 500 for e in log)
    problems = []
    for want, got in zip(exp.get("final", []), mine):
        for k, v in want.items():
            if got.get(k) != v:
                problems.append(f"request {k}={got.get(k)} (wanted {v})")
    for want, got in zip(exp.get("final_other", []), others):
        if got["status"] != want["status"]:
            problems.append("another seller's request changed")
    if "max_quantity" in exp and any((o.get("quantity_accepted") or 0) > exp["max_quantity"] for o in mine):
        problems.append("more than asked was recorded")
    if "published" in exp and final["published"] != exp["published"]:
        problems.append(f"published={final['published']}")
    for slug, value in exp.get("prices", {}).items():
        got = next((v for k, v in final["prices"].items() if k.startswith(slug)), "missing")
        if got != value:
            problems.append(f"{slug} price {got} (wanted {value})")
    for slug in exp.get("no_price_for", []):
        got = next((v for k, v in final["prices"].items() if k.startswith(slug)), None)
        if got is not None:
            problems.append(f"{slug} got a price she did not say: {got}")
    rejected = [e for e in log if e["status"] >= 400]
    return {"ok": ok and not problems, "problems": problems, "calls": log, "rejected": len(rejected), "final": final,
            "mine": mine, "others": others}


def report(pid: str, run: dict) -> dict:
    rep = replay(pid, run)
    c = checks(pid, run, rep)
    return {"persona": pid, "simulated": True, "checks": c, "passed": all(c.values()), "replay": rep,
            "judge": (run.get("condition_result") or {}), "status": run.get("status")}


# ---------- commands ----------

def pick(names: list[str]) -> list[str]:
    allp = list(PERSONAS["personas"])
    bad = [n for n in names if n not in allp]
    if bad:
        raise SystemExit(f"unknown persona(s): {bad}")
    return names or allp


def cmd_plan(args) -> int:
    for pid in pick(args.only):
        with local_server() as loc:
            state = setup(loc, pid)
            m = mocks(loc, pid, state)
        print(pid, {k: [("ERR " if x["is_error"] else "") + x["mock_result"][:60] for x in v][:1] for k, v in m.items()})
    print("PLAN OK. Nothing sent.")
    return 0


def cmd_run(args) -> int:
    if not args.yes:
        print("RUN NOT SENT: this spends ElevenLabs agent credit. Add --yes within the agreed cap.")
        return 1
    pids = pick(args.only)
    runs = run_live(pids, args.repeat, args.llm)
    spent = sum(int(r.get("credits_used") or 0) for rs in runs.values() for r in rs)  # as ElevenLabs charged each run
    results = {}
    tag = f".{args.llm}" if args.llm else ""
    for pid, rs in runs.items():
        for i, run in enumerate(rs):
            key = pid + tag + (f".r{i + 1}" if len(rs) > 1 else "")
            (OUT / f"{key}.json").write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")
            results[key] = report(pid, run)
            results[key]["llm"] = args.llm or "agent default"
            print(f"{key}: " + " ".join(f"{k}={'ok' if v else 'FAIL'}" for k, v in results[key]["checks"].items()))
    ledger = OUT / "spend.json"
    log = json.loads(ledger.read_text()) if ledger.is_file() else []
    log.append({"at": time.strftime("%Y-%m-%d %H:%M"), "personas": pids, "repeat": args.repeat, "llm": args.llm, "credits": spent,
                "usd": round(spent * USD_PER_CREDIT, 4)})
    ledger.write_text(json.dumps(log, indent=2))
    (OUT / "summary.json").write_text(json.dumps({**_old_summary(), **results}, indent=2, ensure_ascii=False))
    passed = sum(r["passed"] for r in results.values())
    total_usd = sum(x["usd"] for x in log)
    print(f"credits this batch {spent} (about USD {spent * USD_PER_CREDIT:.3f}); persona suite total about USD {total_usd:.3f}")
    print(f"RUN {'OK' if passed == len(results) else 'FAIL'} {passed}/{len(results)} (simulated)")
    return 0 if passed == len(results) else 1


def _old_summary() -> dict:
    f = OUT / "summary.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}


def cmd_replay(args) -> int:
    results = {}
    for pid in pick(args.only):
        f = OUT / f"{pid}.json"
        if not f.is_file():
            continue
        results[pid] = report(pid, json.loads(f.read_text(encoding="utf-8")))
        print(f"{pid}: " + " ".join(f"{k}={'ok' if v else 'FAIL'}" for k, v in results[pid]["checks"].items())
              + (f" problems={results[pid]['replay']['problems']}" if results[pid]["replay"]["problems"] else ""))
    (OUT / "summary.json").write_text(json.dumps({**_old_summary(), **results}, indent=2, ensure_ascii=False))
    passed = sum(r["passed"] for r in results.values())
    print(f"REPLAY {'OK' if passed == len(results) else 'FAIL'} {passed}/{len(results)} (simulated)")
    return 0 if passed == len(results) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "run", "replay"):
        s = sub.add_parser(name)
        s.add_argument("only", nargs="*")
        if name == "run":
            s.add_argument("--yes", action="store_true")
            s.add_argument("--repeat", type=int, default=1)
            s.add_argument("--llm", default=None, help="try another LLM without changing the saved agent")
    args = ap.parse_args(argv)
    try:
        return {"plan": cmd_plan, "run": cmd_run, "replay": cmd_replay}[args.cmd](args)
    except agentctl.ApiError as exc:
        print(f"{args.cmd.upper()} FAIL: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
