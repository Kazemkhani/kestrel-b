# Lane 4 progress

Append-only closeout blocks (06-LANES.md section 6).

## WP-02 Stand-in bundle for S-00 (part B), 2026-12-09 07:20 UAE, Claude Code (Opus 5.5) for Lane 4
Verified (with proof):
- `uv run pytest -q` -> 43 passed in 0.25s (tests/test_standin.py: byte-identical runs, checker passes, team-device event excluded, after-24h tap counted once, a tap is never an order, install never overwrites a real bundle; "committed bundle matches a fresh run" seen failing before the bundle existed)
- `uv run python contract/check.py fixtures/bundle/` -> CONTRACT OK: 8 files, fixture=true
- `uv run python contract/check.py data/` -> CONTRACT OK: 8 files, fixture=true
- two runs, `diff -r` -> IDENTICAL
Rejected:
- A morning line saying "3 people pressed Order": the count is taps, not people. Now "Order was pressed 3 times".
Open:
- Every Arabic string in fixtures/inputs/seller-S-00.json and the morning line is a draft for a native Arabic speaker to check (`arabic_checked_by_role` and `text_checked_by_role` are null).
- count_funnel() is a placeholder rule set; WP-14 replaces it with the real funnel builder.
- Not pushed (nonce hook, see Lane 1).
Commits: 1e1f3c0
Hand-off: 2026-12-09 07:20 TO LANE 1: WP-02 part B done at 1e1f3c0. funnel.standin deterministic, CONTRACT OK on fixtures/bundle and data.
For Amir: nothing

## WP-13 Sticker page and wa.me flow, unit 1 (Thursday part), 2026-12-09 07:40 UAE, Claude Code (Opus 5.5) for Lane 4
Verified (with proof):
- server tests written first and seen failing ("2 errors during collection"), then passing
- `uv run python -m funnel.standin` -> STANDIN OK: 8 files in .../fixtures/bundle, fixture=true (exit 0, no diff in fixtures/ or data/)
- `uv run python contract/check.py data/` -> CONTRACT OK: 8 files, fixture=true
- `uv run pytest -q tests/server tests/web` -> 26 passed in 3.08s (Playwright with system Chrome at 390x844 and 1280x720: band visible, at least 16 px; estimate text at least 14 px; zero console errors; no request to another address; no sideways scroll; the button leads to /o/000 with the Arabic text and an order code; a phone set to Arabic opens the Arabic page)
- `curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/s/000` -> 200
- `curl -s localhost:8080/s/000 | grep -c "STAND-IN DATA, NOT A RESULT"` -> 1
- `curl -s "localhost:8080/o/000?p=dates-1kg" | grep -c "wa.me"` -> 0
- `curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/s/061` -> 404
- `grep -rEn "[0-9]{9,}" web/shop server | grep -v 971000000000 | wc -l` -> 0
- `bash scripts/gates.sh` (at 44ed609) -> ALL GATES PASS, exit 0
- screenshots: `uv run python scripts/screens_shop.py` -> SCREENS OK 4; opened and looked at all four
Rejected:
- Inline English source text inside the Arabic price lines: it read out of order. Now on its own line.
- Letting the order code wrap at its hyphen on the demo page. Now kept on one line.
Open:
- Not checked on a real phone, and not on the public address: WP-04 deploy waits for Amir.
- All Arabic (web/shop/i18n/ar.json, server/templates/order_ar.txt, the S-00 catalogue) is an AI draft; a native Arabic speaker must check it (server/templates/CHECKS.md).
- Units 2 and 3 (Friday): hi, ur, ml, tl; the emirate question; shipped OFL fonts (system fonts now, no outside request); web/offline-manifest.json for the offline shop; the /o/ redirect to wa.me for real stickers (503 apology page now); the two-phone check.
- Not pushed (nonce hook).
Commits: 239b18f..44ed609
Hand-off: 2026-12-09 07:40 TO LANE 1: WP-13 unit 1 at 44ed609: /s/000 serves stand-in seller S-00 with the stand-in band; /o/000 shows the demo-order page, no wa.me. Please deploy silah. Check-in 2 link: <silah url>/s/000. Fallback: the GitHub page of web/shop/README.md.
For Amir: push main; WP-04 deploy; a native Arabic speaker for the Arabic.

## WP-13 unit 1, security fix to order codes, 2026-12-09 07:45 UAE, Claude Code (Opus 5.5) for Lane 4
Finding (automated security review, relayed by the coordinator): server/order.py used a 3-character suffix and kept every issued code in a process-wide set that was never cleared, so repeated taps on /o/<n> could use up the code space and raise RuntimeError (denial of service on the order page), and the set grew without bound.
Verified (with proof):
- tests written first and seen failing ("2 errors during collection"; checker tests "2 failed" on the old 3-character rule)
- six characters: contract changed by Lane 1 in one commit (docs/CONTRACT.md, contract/check.py, its tests, stand-in inputs, regenerated bundle) -> `uv run python contract/check.py data/` -> CONTRACT OK: 8 files, fixture=true
- bounded memory: tests/server/test_order.py issues 50,000 codes without error; the recent store stays at or under 20,000; codes in the window are unique
- never raises: every draw colliding (a stuck generator) still returns codes; with make_order_code forced to raise, /o/000 answers 200 with the Arabic order text (no code line)
- rate limits (pack 05 section 9 allows them): 31st tap in a minute from one visitor id -> 429, another visitor -> 200; sticker ceiling 300 a minute -> 429; the limiter keeps at most max_keys keys (20,000 visitors -> at most 1,000 kept in the test)
- `uv run pytest -q tests/server tests/web` -> 35 passed in 3.58s
- `bash scripts/gates.sh` -> ALL GATES PASS, exit 0
- Arabic order text and the gloss still carry the code (S00-G66VQN in the retaken screenshot o-000-en-390x844.png)
Rejected:
- Rate limiting by IP address: pack 04 section 8 and 05 section 3 say the application stores no IP address. Limits use the visitor id (when the page sends one, from WP-14) and the sticker.
- Uniqueness per sticker per day: a bounded store of the most recent 20,000 codes is simpler and covers the funnel's join from confirmation to tap; codes include the seller code, so the store is per seller in effect.
Open:
- The page does not send a visitor id yet (WP-14), so today only the per-sticker ceiling applies to real visitors.
- Counts live in one process: correct only with Cloud Run maximum instances 1 (pack 05 section 6.3); WP-04 must set it.
- The no-code Arabic template (server/templates/order_ar_nocode.txt) is a draft for the native speaker's check.
Commits: a3f85e5..9e219b6
Hand-off: 2026-12-09 07:45 TO LANE 1: order-code fix at 9e219b6 (6-character codes, bounded store, never fails, tap rate limits). WP-04: set max instances 1.
For Amir: nothing new beyond the WP-13 line above.
