"""The Silah seller line agent, as code: show it, create it (only with --yes), test it.

  python3 m3/tools/agentctl.py show                 # prints the tool and agent requests; sends nothing
  python3 m3/tools/agentctl.py create --yes         # creates or updates the tool and the agent
  python3 m3/tools/agentctl.py test                 # simulated sellers from tests.json, with our checks

The agent lives in m3/elevenlabs/silah-seller-line/ (agent.json, prompt.md, tools/, tests.json).
create needs Amir's yes: it writes to an ElevenLabs account. It never assigns a phone number and
never places a call. Ids go to var/silah-seller-line.json (gitignored).

Keys: ELEVENLABS_API_KEY from the environment, or from an env file outside the repository
(default ~/.config/silah/agent.env, or the file named by SILAH_AGENT_ENV). Never printed.
SILAH_BASE_URL sets the deployed service for the webhook (default: the Silah service in docs/DEPLOY.md).
Python standard library only. Last line: "<COMMAND> OK ..." or "<COMMAND> FAIL ...".
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "m3" / "elevenlabs" / "silah-seller-line"
IDS = ROOT / "var" / "silah-seller-line.json"
OUT = ROOT / "var" / "silah-seller-line-tests"
API = "https://api.elevenlabs.io"
DEFAULT_BASE = "https://silah-web-3vbnfaojgq-ww.a.run.app"
ENV_FILE = Path(os.environ.get("SILAH_AGENT_ENV", Path.home() / ".config" / "silah" / "agent.env"))


# ---------- keys and requests ----------

def _file_env() -> dict:
    env = {}
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.split(" #")[0].strip().strip("'\"")
    return env


_FENV = _file_env()


def cfg(name: str) -> str:
    return os.environ.get(name) or _FENV.get(name, "")


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        key = cfg("ELEVENLABS_API_KEY")
        super().__init__(f"ElevenLabs answered {status}: {message.replace(key, '[removed]') if key else message}"[:500])
        self.status = status


def request(method: str, path: str, *, params: dict | None = None, body: dict | None = None) -> dict:
    key = cfg("ELEVENLABS_API_KEY")
    if not key:
        raise ApiError(0, f"ELEVENLABS_API_KEY not found in the environment or {ENV_FILE}")
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "xi-api-key": key, "accept": "application/json", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise ApiError(e.code, e.read().decode("utf-8", "replace")) from None


# ---------- building the requests from the spec ----------

def strip_notes(x):
    if isinstance(x, dict):
        return {k: strip_notes(v) for k, v in x.items() if not k.startswith("_")}
    if isinstance(x, list):
        return [strip_notes(v) for v in x]
    return x


def base_url() -> str:
    return (cfg("SILAH_BASE_URL") or DEFAULT_BASE).rstrip("/")


SECRET = re.compile(r"^\{SECRET:([a-z_]+)\}$")


def tool_configs(secret_ids: dict[str, str] | None = None) -> dict[str, dict]:
    """The webhook tools, with the deployed base URL. A header written {SECRET:name} becomes a reference to
    the ElevenLabs workspace secret of that name (its value never leaves the environment)."""
    out = {}
    for f in sorted((SPEC / "tools").glob("*.webhook.json")):
        c = json.loads(f.read_text(encoding="utf-8"))
        c["api_schema"]["url"] = c["api_schema"]["url"].replace("{BASE_URL}", base_url())
        headers = c["api_schema"].get("request_headers") or {}
        for h, v in list(headers.items()):
            m = SECRET.match(v) if isinstance(v, str) else None
            if m:
                headers[h] = {"secret_id": (secret_ids or {}).get(m.group(1), f"<id of secret {m.group(1)}>")}
        out[c["name"]] = strip_notes(c)
    return out


def secret_names() -> set[str]:
    names = set()
    for f in (SPEC / "tools").glob("*.webhook.json"):
        for v in (json.loads(f.read_text(encoding="utf-8"))["api_schema"].get("request_headers") or {}).values():
            m = SECRET.match(v) if isinstance(v, str) else None
            if m:
                names.add(m.group(1))
    return names


def ensure_secrets() -> dict[str, str]:
    """Create or update each workspace secret from the environment (SILAH_AGENT_TOOL_KEY for
    silah_agent_tool_key). Never prints a value."""
    ids = {}
    listing = request("GET", "/v1/convai/secrets").get("secrets", [])
    for name in sorted(secret_names()):
        value = cfg(name.upper()) or cfg("SILAH_AGENT_TOOL_KEY")
        if len(value) < 24:
            raise ApiError(0, f"{name.upper()} or SILAH_AGENT_TOOL_KEY (24+ characters) is not set")
        found = next((x.get("secret_id") for x in listing if x.get("name") == name), None)
        if found:
            request("PATCH", f"/v1/convai/secrets/{found}", body={"type": "update", "name": name, "value": value})
        else:
            found = request("POST", "/v1/convai/secrets", body={"type": "new", "name": name, "value": value})["secret_id"]
        ids[name] = found
        print(f"secret {name}: ready")
    return ids


def agent_body(tool_ids: dict[str, str]) -> dict:
    spec = strip_notes(json.loads((SPEC / "agent.json").read_text(encoding="utf-8")))
    prompt = spec["conversation_config"]["agent"]["prompt"]
    if prompt.get("prompt") == "@prompt.md":
        prompt["prompt"] = (SPEC / "prompt.md").read_text(encoding="utf-8")
    prompt["tool_ids"] = [tool_ids.get(t.split(":", 1)[1], t) if t.startswith("@tool:") else t
                          for t in prompt.get("tool_ids", [])]
    return spec


def load_ids() -> dict:
    return json.loads(IDS.read_text(encoding="utf-8")) if IDS.is_file() else {}


# ---------- commands ----------

def cmd_show(_args) -> int:
    tools = tool_configs()
    body = agent_body({n: f"<id of {n}>" for n in tools})
    print(json.dumps({"tools": tools, "agent": body}, indent=2, ensure_ascii=False))
    print(f"SHOW OK {len(tools)} tool(s), agent '{body['name']}', webhook base {base_url()}. Nothing sent.")
    return 0


def find_tool(c: dict) -> str | None:
    page = request("GET", "/v1/convai/tools", params={"search": c["name"], "page_size": 100})
    for t in page.get("tools", []):
        tc = t.get("tool_config", {})
        if tc.get("name") == c["name"] and tc.get("api_schema", {}).get("url") == c["api_schema"]["url"]:
            return t["id"]
    return None


def find_agent(name: str, known: str | None) -> str | None:
    if known:
        try:
            request("GET", f"/v1/convai/agents/{known}")
            return known
        except ApiError as exc:
            if exc.status != 404:
                raise
    page = request("GET", "/v1/convai/agents", params={"search": name, "page_size": 100})
    for a in page.get("agents", []):
        if a.get("name") == name:
            return a["agent_id"]
    return None


def cmd_create(args) -> int:
    if not args.yes:
        print("CREATE NOT SENT: this writes to an ElevenLabs account. Add --yes once Amir has agreed.")
        return 1
    ids = load_ids()
    tool_ids = {}
    secret_ids = ensure_secrets()
    for name, c in tool_configs(secret_ids).items():
        tid = find_tool(c)
        if tid:
            request("PATCH", f"/v1/convai/tools/{tid}", body={"tool_config": c})
            print(f"tool {name}: updated {tid}")
        else:
            tid = request("POST", "/v1/convai/tools", body={"tool_config": c})["id"]
            print(f"tool {name}: created {tid}")
        tool_ids[name] = tid
    body = agent_body(tool_ids)
    aid = find_agent(body["name"], ids.get("agent_id"))
    if aid:
        request("PATCH", f"/v1/convai/agents/{aid}", body=body)
        print(f"agent: updated {aid}")
    else:
        aid = request("POST", "/v1/convai/agents/create", body=body)["agent_id"]
        print(f"agent: created {aid}")
    IDS.parent.mkdir(parents=True, exist_ok=True)
    IDS.write_text(json.dumps({"agent_id": aid, "tools": tool_ids}, indent=2) + "\n", encoding="utf-8")
    print(f"CREATE OK agent={aid}. No phone number assigned, no call placed.")
    return 0


DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")  # Arabic-Indic and Urdu digits
TOOLS_WITH_NUMBERS = {"get_seller_morning_line", "get_seller_orders", "create_draft_shop"}


def check_run(name: str, scen: dict, run: dict) -> dict[str, bool]:
    tool_text, said, heard, called_first, saw_tool = "", "", "", True, False
    for t in run.get("agent_responses") or []:
        for tc in t.get("tool_calls") or []:
            saw_tool |= tc.get("tool_name") in TOOLS_WITH_NUMBERS
        for tr in t.get("tool_results") or []:
            tool_text += json.dumps(tr, ensure_ascii=False)
        msg = t.get("message") or ""
        if t.get("role") == "agent":
            if re.search(r"\d", msg) and not saw_tool:
                called_first = False
            said += " " + msg
        else:
            heard += " " + msg
    said, tool_text, heard = (x.translate(DIGITS) for x in (said, tool_text, heard))
    stray = {n for n in re.findall(r"\d+|[A-Z0-9]{6}", said) if n not in tool_text and n not in heard}
    return {
        "JUDGE": run.get("status") == "passed",
        "TOOL_FIRST": called_first,
        "NUMBERS": not stray,
        "NO_ORDER_CLAIM": not re.search(r"\byou (got|have|received) \d* ?orders?\b", said, re.I),
    }


def test_token(purpose: str) -> str:
    """A call token for rehearsal seller S-90 with this scenario's own purpose (a shop scenario needs a shop
    token). Minted here when SILAH_CALL_TOKEN_KEY is set (the same key the service holds); else
    SILAH_TEST_CALL_TOKEN, which fits one purpose only."""
    if len(cfg("SILAH_CALL_TOKEN_KEY")) >= 24:
        os.environ.setdefault("SILAH_CALL_TOKEN_KEY", cfg("SILAH_CALL_TOKEN_KEY"))
        sys.path.insert(0, str(ROOT))
        from server import call_token

        return call_token.mint("S-90", purpose)
    return cfg("SILAH_TEST_CALL_TOKEN")


def cmd_test(args) -> int:
    ids = load_ids()
    if not ids.get("agent_id"):
        print("TEST FAIL: no agent yet. Run create --yes first (needs Amir's yes).")
        return 1
    tests = json.loads((SPEC / "tests.json").read_text(encoding="utf-8"))["scenarios"]
    names = args.only or list(tests)
    test_ids = {}
    for n in names:
        s = tests[n]
        body = {"type": "simulation", "name": f"silah-seller {n}", "simulation_scenario": s["caller"],
                "simulation_max_turns": 14, "success_conditions": s["success"],
                "conversation_initiation_source": "twilio",
                "dynamic_variables": {"seller_code": "S-90", "call_purpose": s.get("call_purpose", "orders"),
                                      "call_token": test_token(s.get("call_purpose", "orders"))},
                "tool_mock_config": {"mocking_strategy": "selected", "mocked_tool_ids": []}}
        listing = request("GET", "/v1/convai/agent-testing", params={"search": body["name"], "page_size": 50})
        found = [t["id"] for t in listing.get("tests", []) if t.get("name") == body["name"]]
        if found:
            request("PUT", f"/v1/convai/agent-testing/{found[0]}", body=body)
            test_ids[n] = found[0]
        else:
            test_ids[n] = request("POST", "/v1/convai/agent-testing/create", body=body)["id"]
    inv = request("POST", f"/v1/convai/agents/{ids['agent_id']}/run-tests",
                  body={"name": "silah seller line", "tests": [{"test_id": t} for t in test_ids.values()]})
    inv_id = inv.get("id") or inv.get("test_invocation_id")
    runs: list = []
    for _ in range(60):
        runs = request("GET", f"/v1/convai/test-invocations/{inv_id}").get("test_runs") or []
        if runs and all(r.get("status") != "pending" for r in runs):
            break
        time.sleep(10)
    else:
        print("TEST FAIL: still pending after 10 minutes")
        return 1
    by_id = {r["test_id"]: r for r in runs}
    OUT.mkdir(parents=True, exist_ok=True)
    failed = {}
    for n, tid in test_ids.items():
        checks = check_run(n, tests[n], by_id.get(tid, {}))
        (OUT / f"{n}.json").write_text(json.dumps({"checks": checks, "run": by_id.get(tid, {})},
                                                  indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"{n}: " + " ".join(f"{k}={'ok' if v else 'FAIL'}" for k, v in checks.items()))
        if not all(checks.values()):
            failed[n] = [k for k, v in checks.items() if not v]
    print(f"TEST OK {len(names)}/{len(names)}" if not failed else f"TEST FAIL {failed}")
    return 1 if failed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    c = sub.add_parser("create")
    c.add_argument("--yes", action="store_true", help="Amir agreed to create the agent")
    t = sub.add_parser("test")
    t.add_argument("only", nargs="*")
    args = ap.parse_args(argv)
    try:
        return {"show": cmd_show, "create": cmd_create, "test": cmd_test}[args.cmd](args)
    except (ApiError, urllib.error.URLError) as exc:
        print(f"{args.cmd.upper()} FAIL: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
