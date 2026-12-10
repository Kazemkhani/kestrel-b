# Lane 1 findings

Where a brief and reality disagree, and what was done about it.

## 2026-12-09 WP-02
- Contract v1 adds six seller keys that pack 05 section 6.3 does not name but pack 04 section 4 puts on the shop page or that the server needs: `seller_code`, `stall_name`, `intro_en`, `delivery`, `voice_note`, `status`. Each is marked "added at v1" in docs/CONTRACT.md. Decided before the freeze, so nothing is renamed later.
- The phone rule also catches UAE mobile numbers written with spaces or hyphens (`+971 5x xxx xxxx`, `05x-xxx-xxxx`), not only unbroken runs; the brief's rule alone would miss them.
- `stickers.json` entries are a list of objects with `number`; pack 05 did not fix the shape. Written into docs/CONTRACT.md section 2.2.
- Push to main is blocked on this machine by a hook that needs Amir's session nonce. The session did not fetch the nonce itself: a refusal applies to the goal (pack 06 section 7, fence 8).

## 2026-12-09 WP-03
- Unit 2 (G5 to G9) was pulled forward from Friday: this session's instruction asks for `bash scripts/gates.sh` ending ALL GATES PASS, and WP-13's acceptance needs it. Unit 1 alone ends FAST GATES PASS.
- The guard's phone rule ignores digit runs bounded by letters, so hexadecimal hashes in uv.lock are not read as phone numbers (a test covers it). It also catches UAE mobiles written with spaces or hyphens.
- The machine has a global core.hooksPath whose pre-commit chains to .git/hooks/pre-commit. install-hooks.sh relies on that chain and checks for it; on a machine without a global hooks folder git runs .git/hooks directly.
- gates.sh deletes dist/ at the start, so G3's tests never read a stale build and G5 rebuilds it for G6 and G7. A person who runs the local server after the gates gets dist/site/ (server rule: dist/site when present, else web/).
- smoke.py and offline_check.py use Google Chrome at its macOS path when present (or SILAH_CHROME); no Playwright browser download was needed on this machine.

## 2026-12-09 machine
- uv's cache is set (in ~/.config/uv/uv.toml) to /Volumes/Archive/MacMini/Dev-Cache/uv. The Archive SSD stopped answering at about 07:26 (`ls` there times out, "Interrupted system call"), so every `uv run` hung, including the saqi clone's pre-commit hook (a stuck `uv run --quiet python scripts/guard.py` from saqi/.git/hooks/pre-commit, started 07:27:36). This session worked around it with UV_CACHE_DIR pointing at a local folder, per command; no config was changed.

## 2026-12-09 contract change
- Order code suffix changed from 3 to 6 characters (S02-7K3 to S02-7K3QMA) after a security review, before any real event existed; contract_version stays "1" because no key was added, removed or renamed. Cost: a longer code for the seller to read in the morning line; she confirms with buttons on her seller page, never by typing. Pack 04 section 5 still shows the 3-character example.

## 2026-12-10 voice to shop
- Languages: pack 04 lists Tagalog as a default visitor language; Amir's brief for 15 Dec asks for English, Hindi, Urdu, Malayalam, Russian and Chinese beside Arabic. Followed Amir; `tl` stays a known code in the checker so nothing breaks.
- Providers changed mid-session at Amir's request (tatweer/ELEVENLABS.md): Scribe for speech to text, eleven_v4 for the stand-in voice and the listen audio; Gemini on Vertex AI stays for structuring and translation.
- The model id was read on the provider pages, not typed from memory: gemini-3.8-flash (Vertex model page, location global), scribe_v3 (ElevenLabs models page), eleven_v4 (account models list). Vertex pricing page would not render for the fetcher; the AI Studio page lists USD 0.75 / 3.75 per million until 31 Dec 2026, so the cost log uses the 2027 rates (1.50 / 7.50) to stay conservative.
- Scribe wrote the stand-in's spoken prices as digits ("بـ 35 درهم"); the numbers rule reads digits of any script and Arabic number words, so either form works.
- scripts/numbers.py (G9) shadows the standard numbers module for scripts run from scripts/; Pillow then fails to import. New scripts replace sys.path[0] with the repository root.
- A stale dist/site (built before new web files existed) makes the local server miss them; gates.sh deletes dist/ first, a manual test run does not.
