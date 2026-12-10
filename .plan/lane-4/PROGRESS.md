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

## WP-13 unit 1, second security fix to tap limits, 2026-12-09 07:50 UAE, Claude Code (Opus 5.5) for Lane 4
Finding (second automated review, relayed by the coordinator): allow_tap() keyed the visitor check on a client-chosen id (or none) and then fell through to one shared per-sticker bucket, so anyone could send taps with no id or fresh ids, empty the sticker's bucket and lock real visitors out with 429.
Verified (with proof):
- tests written first and seen failing ("2 errors during collection")
- a limit never stops a page: with every limiter exhausted, /o/000 answers 200 with the Arabic order text; over-limit taps are shown and not counted (the tap hook, where WP-14 logs events, is not called); the 429 path is removed
- server-issued visitor id: cookie silah_v = 16 random hex characters, a dot, HMAC-SHA256 signature; key from SILAH_VISITOR_KEY, else a public DEVELOPMENT KEY labelled as such; tampered, foreign-key and garbage values verify to None (tests/server/test_visitor.py)
- forged cookies never lock out a signed visitor: 80 taps with a forged cookie are all 200 and only 60 are counted; a fresh signed visitor is then still counted
- bounded: limiters keep at most max_keys keys and at most `limit` timestamps per key in a 60-second window (20,000 visitors -> at most 1,000 kept; 500 taps on one key -> at most 5 kept)
- `uv run pytest -q tests/server tests/web` -> 43 passed in 4.01s
- `bash scripts/gates.sh` (at 10fe95e) -> ALL GATES PASS, exit 0
Rejected:
- Returning 429 to a visitor over a limit (the first fix): it let an attacker lock real visitors out.
- Issuing a cookie on /o/: only the shop page issues one, so a client that drops cookies stays in the unsigned bucket.
Open:
- A coarse network limit belongs at the edge (Cloud Run or a load balancer) once WP-04 deploys; the app keeps no IP address, so it cannot do this itself.
- WP-04 must set SILAH_VISITOR_KEY (Secret Manager) and Cloud Run maximum instances 1; with the development key a visitor id could be forged (it would still only affect counting).
- Anyone can still obtain many signed ids by loading the shop page repeatedly and so inflate tap counts (not lock anyone out). Taps are never the headline number; the headline is enquiries the seller confirms.
- An over-limit tap still gets an order code that is not logged; a seller's later confirmation of it would not join a tap.
Commits: 10fe95e
Hand-off: 2026-12-09 07:50 TO LANE 1: tap limits fixed at 10fe95e: count-only limits, server-signed visitor cookie. WP-04: set SILAH_VISITOR_KEY in Secret Manager, max instances 1, and a coarse limit at the edge.
For Amir: at deploy, a SILAH_VISITOR_KEY secret.

## WP-13 unit 1, third security review (three points), 2026-12-09 08:00 UAE, Claude Code (Opus 5.5) for Lane 4
Verified (with proof), each test written first and seen failing (3 failed, 7 failed, 2 failed):
- fail closed (c364926): without SILAH_VISITOR_KEY the server refuses to start unless OFFLINE=1 (the repository's offline flag; pack 05 names no SILAH_OFFLINE); with the development key every cookie verifies as unsigned
- cookie age and ceiling (71de127): cookie = id.issued.signature; a cookie under 30 seconds old taps in the unsigned bucket; counted signed taps capped at 300 a minute per sticker; cookies dated more than 60 s ahead refused
- count before code (this commit): uncounted taps show a code that is never stored; 200 uncounted taps leave the store size unchanged; a counted tap adds one
- `uv run pytest -q tests/server tests/web tests/console` -> 55 passed; `bash scripts/gates.sh` -> ALL GATES PASS
Open:
- A coarse network limit belongs at the edge (Cloud Run or a load balancer) once WP-04 deploys.
- WP-04: set SILAH_VISITOR_KEY or the service will not start (by design).
Hand-off: 2026-12-09 08:00 TO LANE 1: limits hardened (fail-closed key, aged cookies, sticker ceiling, count before code). WP-04 must set SILAH_VISITOR_KEY.

## WP-13 unit 1, fourth review point (silent suppression), 2026-12-09 08:10 UAE, Claude Code (Opus 5.5) for Lane 4
Verified (with proof), tests written first and seen failing (5 failed):
- the shared sticker cap is checked before the visitor quota: with the cap full, a signed visitor's quota stays at 0 hits
- every tap refused by a limit is recorded per sticker with its reason (sticker_limit, visitor_limit, unsigned_limit); counted taps record nothing
- contract v1 adds taps_not_counted and taps_not_counted_by_reason to every funnel block (checker, document, stand-in in one commit); screen rule "taps not counted (limit reached): N"
- `uv run pytest -q` -> 119 passed; `bash scripts/gates.sh` -> ALL GATES PASS
Open:
- Issuance limits per network (how many cookies one network can get) belong at the Cloud Run edge once WP-04 deploys; the app keeps no IP address.
- The not-counted record lives in server memory (ratelimit.not_counted()); WP-14 must write it into data/funnel.json, and WP-16 and WP-18 must show the line on the seller page and the evidence card.
- No further rate-limit mechanisms in this package, as agreed with the coordinator.

## Shipping test prices at /ship-quote (wp/shipping-quotes), 2026-12-10 10:30 UAE, Lane 4 (Syed)
Verified (with proof):
- `uv run pytest -q tests/shipping` -> 93 passed in 0.99s: each adapter (Aramex, DHL Express, FedEx, UPS) reads its ok and not-available examples, refuses unusable answers and foreign currencies, calls only its sandbox host over HTTPS and builds the documented request; the 5-second limit (a carrier sleeping 10 s times out at a 0.2 s test limit while the other answers, in under 1 s; an httpx ReadTimeout is a timeout); four 0.3 s carriers answer in under 0.9 s together; cache hit, expiry, size cap, timeouts and errors not kept; not available offline (Ghayathi) and from every sandbox; OFFLINE=1 never touches the network; distinctive fake keys absent from DEBUG logs, quotes and the page on success and on failure
- the keys test first failed: httpx logged the DHL URL with the account number at INFO. Fixed with a filter on the httpx logger that writes REDACTED
- `bash scripts/gates.sh` -> ALL GATES PASS (G9 NOT YET ON, as before)
- page opened in Chrome at 390x844 and 1280x720 from the local server: zero console errors after adding the empty icon link the shop pages use, no request to another address, no sideways scroll; screenshot looked at
Rejected:
- A carrier SDK per carrier: four plain httpx adapters keep the request and parsing visible and need no new library.
- Converting a USD price to AED: a foreign-currency answer is shown as "Could not get a test price".
- Treating FedEx SERVICE.UNAVAILABLE.ERROR as not available: it is FedEx's outage code.
Open:
- No live sandbox call yet: no carrier keys. ws.dev.aramex.net did not answer within 12 s on 10 Dec 2026, so even Aramex's shared public test account could not be used. Every fixture is an example in the documented shape with an invented price, labelled `"recorded": null`; `uv run python -m shipping.record` replaces them once keys exist.
- shipping/fixtures/coverage.json is stand-in data (FedEx not from Mezaira'a or Ghayathi, UPS not from Ghayathi), labelled on the page.
- The Arabic on the page is a machine translation for a native speaker to check.
- LIBRARIES.md did not exist in the repository; the library list is shipping/LIBRARIES.md (root files are Lane 1's).
Commits: 4624e93..a3c0112
Hand-off: 2026-12-10 10:30 TO LANE 1: /ship-quote merged into dev. Please add `/ship-quote` and `/ship-quote?town=ghayathi&city=dubai&kg=2` to scripts/routes.txt and the carrier variable names in shipping/README.md to .env.example.

## What delivery costs: Gulf destinations, the art-directed page, Arabic, tied into the shop (wp/ship-quote-gcc), 2026-12-10 21:50 UAE, Lane 4 (Syed)
Verified (with proof):
- `uv run pytest -q --ignore=tests/web` -> 407 passed; `uv run pytest -q tests/web` -> 42 passed (design rules at 390x844 and 1440x900 for shipping in English and Arabic, shop, home)
- new tests: each carrier's request for a parcel abroad (Aramex EXP/PPX with a customs value, DHL customs declarable, FedEx one commodity in DHS, UPS ship-to country), every destination's country, the Arabic page right to left with every price "سعر تجريبي", the language switch keeping the question, the customs and duties lines only abroad, destinations grouped by country, weight chips, errors in the page language, the shop link in its language and from her town, the home step keeping the reader's language
- screenshots looked at: /ship-quote English and Arabic at 390 and 1440, the shop's delivery section in English and Arabic, the home page's step 6 in Arabic; zero console errors, no sideways scroll
- design references regenerated for ship, ship-ar (new), shop-en, shop-ar, home, home-ar only; the sellers references were restored and still pass
- `bash scripts/gates.sh` -> ALL GATES PASS (G9 NOT YET ON); G8 review list unchanged at 32 items
Rejected:
- An SVG data URI for the select's chevron: test_shop_brand allows only the site's own files in shop.css. Drawn with two borders instead.
- A number field for the weight: five chips are easier on a phone; a weight typed into the address (2.5) gets its own chip.
- A declared-value field on the form: one more field for every seller, for a number only Aramex and FedEx ask for. A stated 100 AED assumption instead, in the About panel.
Open:
- Still no carrier keys, so every price is an example response; untested whether each sandbox accepts the Gulf request shapes.
- New machine translations for a native speaker: the shipping page's Arabic and the shop's "What delivery costs" link in hi, ur, ml, ru, zh.
Hand-off: 2026-12-10 21:50 TO LANE 1: /ship-quote redesigned in the brand, Arabic at ?lang=ar, Gulf destinations, linked from the shop. Please add /ship-quote?town=liwa&city=riyadh&kg=2&lang=ar to scripts/routes.txt and the carrier variable names (shipping/README.md) to .env.example.

## /ship-quote: prices only after the button (wp/ship-quote-submit), 2026-12-10 22:20 UAE, Lane 4 (Syed)
Verified (with proof): a link with town, city and kg but no go fills in the form and shows no prices (the home page's link); "Get test prices" sends go=1 and the tag appears (clicked in Chrome on the local server); bad values in a link show the form without an error, after the button a 400; the language switch carries go only once prices were asked for. `uv run pytest -q tests/shipping tests/server` -> 264 passed; `bash scripts/gates.sh` -> ALL GATES PASS. Design references unchanged (their URLs now include go=1).
Hand-off: 2026-12-10 22:20 TO LANE 1: for routes.txt, the Arabic route is now /ship-quote?town=liwa&city=riyadh&kg=2&lang=ar&go=1; the existing /ship-quote?town=liwa&city=dubai&kg=2 now shows the filled-in form without prices.
