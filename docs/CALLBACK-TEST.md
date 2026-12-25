# The call that starts by itself when an order arrives

**Status, 24 December 2026: on the branch `silah-callback-test-devina`, not on `main`, waiting for the team's decision.** It works from start to finish with a pretend phone. No real call has been placed.

## Try it now (no keys, no cost, no real phone)

```bash
uv run python scripts/callback_demo.py
```

Open http://localhost:8095 and press "Turn on". Order on the left: the phone on the right rings by itself. Answer and say yes. Silah reads the item, amount and price back; say yes again, and the buyer's page shows it.

## How it works

1. A buyer orders on a shop whose seller has a basic phone (`/s/090`). Silah stores the order, as it does today.
2. `python -m server.calls watch` looks every 5 seconds. When an order is waiting that she has not been called about, it places the call.
3. The agent reads her the order. Her answer is saved only after it is read back and she says a clear yes (`server/heard.py`), and then reaches the buyer's page.

A WhatsApp order never starts a call: it goes straight to the seller, and Silah cannot see whether it was sent.

The watcher runs on a teammate's laptop, not on the public server, because the ElevenLabs key never goes to the cloud. Calls stop when the laptop sleeps or the command is closed. The website's own code is unchanged.

**Limits.** Only the sellers named in the command. 08:00 to 21:00, UAE time; a night order waits for the morning. Three calls a day, 45 minutes apart, never after she said stop. If she does not pick up, it does not ring again for the same order. Two watchers cannot ring her twice.

**To decide for the stage.** The sample shop's own call (`server/demo.py`) makes a real order for S-00 but does not start the call; `--seller S-00` could. The 45 minutes and three calls a day would then block a quick second run.

## Before the first real call (needs Amir)

- [ ] A phone number on the ElevenLabs agent. It has none yet.
- [ ] A teammate's own phone as S-90's `phone` in the private registry, and that teammate's yes.
- [ ] The `stop_calls` tool added to the live agent, so "do not call me again" is recorded.
- [ ] On the laptop, in one shell only and never in a file: `GOOGLE_CLOUD_PROJECT`, `SILAH_PRIVATE_BUCKET`, `ELEVENLABS_API_KEY`, `SILAH_AGENT_ID`, `ELEVENLABS_PHONE_NUMBER_ID`, `SILAH_CALL_TOKEN_KEY` (the same one as the live service), and a Google sign-in that may read and write the private bucket.
- [ ] Amir's yes to the cost and to real calls.

First without calling anyone. It says whom it would call:

```bash
uv run python -m server.calls watch --seller S-90
```

Then for real. Both switches are needed:

```bash
SILAH_CALLS_LIVE=1 uv run python -m server.calls watch --seller S-90 --yes
```

## Before merging to `main`

- [ ] One real call to a teammate's phone has worked from start to finish, at least twice.
- [ ] `JUDGES.md` still says a team member must start each call. Change that only once it is true.
- [ ] `bash scripts/gates.sh` ends `ALL GATES PASS`.
