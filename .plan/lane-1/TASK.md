# Lane 1 task

WP-03 Gates script and guard, silah side. 2026-12-09 (UAE), Claude Code (Opus 5.5) working for Amir.

Goal: one command, `bash scripts/gates.sh`, that runs every check and ends with exactly one line, `ALL GATES PASS` or `GATES FAILED: <names>`, plus a guard that stops a key, a phone number or a private file from ever being committed.

Unit 1 (guard, hook, fast gates G1 to G4) is the brief's Thursday unit. Unit 2 (build, smoke, network-off, claims, numbers stub; G5 to G9) is the brief's Friday unit, pulled forward because Amir's instruction for this session asks for `bash scripts/gates.sh` ending `ALL GATES PASS`, and WP-13's acceptance needs the full gates. Recorded in FINDINGS.md.

## Acceptance checks (from the brief)

```
uv run python scripts/guard.py           # GUARD OK
bash scripts/install-hooks.sh            # HOOK INSTALLED
uv run pytest -q tests/contract          # N passed
uv run python scripts/build.py           # BUILD OK <bytes>
uv run python scripts/claims.py          # CLAIMS OK
bash scripts/gates.sh --fast; echo "exit $?"   # FAST GATES PASS then exit 0
bash scripts/gates.sh; echo "exit $?"          # ALL GATES PASS then exit 0
```

Then prove a gate can fail: "salinity map" in a web file of a scratch clone, `claims.py` there prints CLAIMS FAIL; delete the scratch clone.

## Steps

Unit 1

- [ ] tests/contract/test_guard.py first; watch it fail
- [ ] scripts/guard.py, scripts/install-hooks.sh (chains with the machine's global hook, never replaces it)
- [ ] scripts/gates.sh with G1 to G4 and --fast
- [ ] run `bash scripts/gates.sh --fast` bare; commit "Guard, pre-commit hook and fast gates"

Unit 2

- [ ] scripts/build.py, smoke.py, routes.txt, offline_check.py, offline_selectors.txt, claims.py, numbers.py
- [ ] tests/contract/test_claims.py; scripts/README.md
- [ ] gates.sh to G9; run bare; commit "Build, browser gates, claims and numbers stub"
- [ ] scratch-clone proof that claims can fail
- [ ] closeout, hand-off line with the routes and selectors interface
