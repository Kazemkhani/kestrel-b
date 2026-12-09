# Lane 4 task

WP-02 part B, stand-in bundle for the invented seller S-00. 2026-12-09 (UAE), Claude Code (Opus 5.5) working for Amir, covering Lane 4 because the Lane 4 teammate has not started.

Goal: invented inputs in fixtures/inputs/, funnel/standin.py writing a deterministic stand-in bundle into fixtures/bundle/ and installing it into data/, with its test.

## Acceptance checks

```
uv run pytest -q                                  # N passed
uv run python contract/check.py fixtures/bundle/  # CONTRACT OK: <n> files, fixture=true
uv run python contract/check.py data/             # CONTRACT OK: <n> files, fixture=true
two runs of funnel.standin, diff -r               # IDENTICAL
```

## Steps

- [x] fixtures/inputs/ (seller S-00, two products with invented prices, bindings 001 stall, 002 and 003 boxes, 22 invented events with the awkward cases)
- [x] fixtures/registry.example.json (placeholder number, 32 x token)
- [x] funnel/standin.py, tests/test_standin.py
- [x] run with --out fixtures/bundle --install; checker on both folders
- [ ] commit "Stand-in bundle for seller S-00 from funnel.standin"
