# Lane 1 progress

Append-only closeout blocks (06-LANES.md section 6).

## WP-02 Silah scaffold and contract v1 (part A), 2026-12-09 07:20 UAE, Claude Code (Opus 5.5)
Verified (with proof):
- pwd: `pwd` -> /Users/amirclaw/work/tatweer-build/silah
- tests: `uv run pytest -q` -> 43 passed in 0.25s (checker tests written first and seen failing: "1 error during collection" against an empty checker)
- `uv run python contract/check.py fixtures/bundle/` -> CONTRACT OK: 8 files, fixture=true
- `uv run python contract/check.py data/` -> CONTRACT OK: 8 files, fixture=true
- two runs of funnel.standin into the scratchpad, `diff -r` -> IDENTICAL
- `grep -rEn "(971|05)[0-9]{7,}" --include='*.json' . | grep -v 971000000000 | wc -l` -> 0
- `test ! -e private/registry.json && echo NO-PRIVATE-FILE` -> NO-PRIVATE-FILE
- `git status --short` -> empty
- scripts/gates.sh: not yet written (WP-03 is the next package)
Rejected:
- none
Open:
- Not pushed: the machine's pre-push hook blocks pushes to main without Amir's session nonce. Commits are local on main until Amir pushes or supplies the nonce.
- D-03 lane names and D-05 licence unanswered: docs/LANES.md marks lanes 3 to 5 "default, not yet confirmed"; LICENSE-PENDING.md instead of LICENSE.
- server/Dockerfile not built (no docker build in this session; WP-04 builds it).
Commits: 9899ca6..1e1f3c0
Hand-off: 2026-12-09 07:20 TO LANE 4: WP-02 done at 1e1f3c0. silah contract v1 frozen (docs/CONTRACT.md); registry and live catalogue shapes documented, never committed. server/ is yours from now; WP-13 next. Stand-in bundle for S-00 in data/.
For Amir: push main (blocked by the nonce hook); answer D-05 (licence).

## WP-03 Gates script and guard (silah, units 1 and 2), 2026-12-09 07:25 UAE, Claude Code (Opus 5.5)
Verified (with proof):
- guard self-test written first and seen failing (12 errors, no guard yet), then `uv run pytest -q tests/contract/test_guard.py` -> 12 passed
- `uv run python scripts/guard.py` -> GUARD OK
- `bash scripts/install-hooks.sh` -> HOOK INSTALLED (the machine's global hooks folder chains to .git/hooks/pre-commit; commit 3665bb2 printed "GUARD OK" from the hook)
- `uv run pytest -q tests/contract` -> 45 passed in 2.93s
- `uv run python scripts/build.py` -> BUILD OK 471 (offline build: no pages listed yet in web/offline-manifest.json)
- `uv run python scripts/claims.py` -> CLAIMS OK
- `bash scripts/gates.sh --fast; echo "exit $?"` -> FAST GATES PASS, exit 0
- `bash scripts/gates.sh; echo "exit $?"` -> G9 NUMBERS: NOT YET ON (WP-22 switches it on), ALL GATES PASS, exit 0
- gate can fail: scratch clone with "salinity map" in web/proof.html -> CLAIMS FAIL: web/proof.html:1: say palm vigour and well reading, exit 1; scratch clone deleted
Rejected:
- Setting core.hooksPath in the clone: it would silently stop the machine's global secret scan. The installer writes .git/hooks/pre-commit only and reports HOOK NOT ACTIVE when it would not run.
Open:
- saqi side of WP-03 not done in this session (out of scope: silah only).
- Not pushed (nonce hook).
Commits: 7fef56d..3665bb2
Hand-off: 2026-12-09 07:25 TO ALL: WP-03 done at silah@3665bb2 (saqi side not done). Run bash scripts/gates.sh before every push and read the last line. Lanes 3 and 4: list pages in web/offline-manifest.json, mark views with data-test, ask me to add routes and selectors. G9 switches on when Lane 5 creates docs/pitch/ALLOWED-NUMBERS.txt.
For Amir: push main (blocked by the nonce hook).

## Voice to shop (Check-in 2 promise for 15 Dec), 2026-12-10 07:15 UAE, Claude Code (Opus 5.5)
Verified (with proof):
- numbers rule, tests first (seen failing: collection error, then 12 failed on the span cases): `uv run pytest -q tests/onboard/test_numbers.py` -> 33 passed. A price quote must cover one whole number expression of the transcript: "وثلاثين درهم" cut from "بخمسة وثلاثين درهم" gives no price, "خمسين" cut from "مية وخمسين" gives none, "35" and "٣٥" pass (coordinator's review finding 1, pushed at 03e4f50)
- null-price rule: the stand-in script says no price for the luqaimat; the real run and the replay both give `price.value` null with "the seller did not say a price" (tests/onboard/test_pipeline.py, tests/onboard/test_standin_replay.py); a number the model offers is ignored and flagged
- approve gate: `uv run python -m onboard approve --seller S-00 --sha <sha> --out ...` -> "NOT PUBLISHED: not approved ...", exit 2; with --approve -> "PUBLISHED: S-00 with 3 products"; a draft whose hash differs from the read-back is refused; a draft is never on a page (/s/014 answers 503 until approval; test_voice_shop.py)
- privacy findings (coordinator, tests first each time): only named media published, a stray recording never (393a00a); phone-like numbers masked in any script, with any separators, or said digit by digit (393a00a); transcript never published for a real seller, refused by make_draft, approve() and the checker (9959075); /m/ media use the shop page's registry gate, fail closed, Cache-Control private, max-age=300 (979c761)
- real run on Vertex AI and ElevenLabs: Scribe scribe_v3 transcribed the 19.7 s stand-in note ("بـ 35 درهم", "بـ 20 درهم"); gemini-3.8-flash structured and translated; spend from var/costs/voice-to-shop.jsonl: Vertex USD 0.0768 estimated at list price (4 calls), ElevenLabs 3,093 characters, Scribe 75.2 audio seconds
- replay: `uv run pytest -q tests/onboard/test_standin_replay.py` -> 4 passed; the recorded outputs rebuild fixtures/inputs/voice/S-00/catalogue.json byte for byte, with no network
- shop in seven languages: `uv run pytest -q tests/server tests/web` covers ar, en, hi, ur, ml, ru, zh (200, lang and dir, rtl for ar and ur, every name and description, machine-translation note, voice clip is the original audio, listen audio hash equals the page's words, stale audio hidden), browser tests at 390x844 and 1280x720 in all seven
- the Arabic listen file transcribed back by Scribe says the page's words (checked once by hand)
- screenshots: `uv run python scripts/screens_shop.py` -> SCREENS OK 9; looked at s-000-ar, s-000-ur and s-000-zh (390x844)
- `uv run pytest -q` -> 240 passed
- `git status --porcelain private var | wc -l` -> 0; `grep -rEn "[0-9]{9,}" onboard server web/shop/*.html web/shop/*.js web/shop/i18n | grep -v 971000000000` -> one line, the digit translation table in onboard/pipeline.py, not a number
- scripts/gates.sh: ALL GATES PASS (G9 NOT YET ON)
Rejected:
- Gemini speech to text: replaced by ElevenLabs Scribe at Amir's request (coordinator, 10 Dec).
- Google text to speech for the stand-in voice: Cloud Text-to-Speech is not enabled on nova-signal-media and enabling it is a cloud change; then replaced by ElevenLabs eleven_v4 at Amir's request.
- ElevenLabs library voices (cloned professionals): only premade stock voices used (Matilda for the stand-in note, River for listen).
- Publishing her transcript as the page's intro: replaced by the short description she hears in the read-back (privacy finding).
Open:
- The presenter page (record, photograph, read back and approve on a phone) is not built; the command works. WP-15's onboarding page remains to be done.
- No edit command for corrections at the read-back (record again or drop the product).
- Every translation and every Arabic string (interface, transcript, description) is machine made; a native speaker of each language must check them. arabic_checked_by_role is null.
- The live bucket paths (publish to and media from SILAH_PRIVATE_BUCKET) are written but never run against a real bucket (no deploy, no bucket in this session).
- Not checked on a real phone or with a real seller's voice; Gulf dialect accuracy of Scribe is unmeasured beyond one machine-voiced note.
- The old hand-written stand-in input (fixtures/inputs/seller-S-00.json) was removed in 9959075 rather than in the stand-in commit (it was staged at the time).
- scripts/numbers.py shadows the standard library's numbers module for any script run from scripts/; the new scripts work round it.
Commits: d5a81b3..(this closeout)
Hand-off: 2026-12-10 07:15 TO ALL: voice to shop on dev: `python -m onboard make / readback / approve --approve`; /s/000 is now the voice-made stand-in in seven languages with a voice clip and a listen button. Model IDs pinned in docs/MODELS.md. Contract v1 additive keys in docs/CONTRACT.md section 2.1.1.
For Amir: native-speaker checks for ar, ur, hi, ml, ru, zh; merge dev to main when happy; rotate the ElevenLabs key after the hackathon (ELEVENLABS.md).
