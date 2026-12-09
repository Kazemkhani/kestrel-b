# Lane 1 task

WP-02 part A, Silah scaffold and contract v1. Started 2026-12-09 (UAE), Claude Code (Opus 5.5) working for Amir. Lane 4's part B is covered in the same session because the Lane 4 teammate has not started.

Goal: create the silah repository with every folder, the frozen data contract version 1 (event shape, private registry shape, live catalogue rule), the contract checker, and a minimal server that WP-13 grows into the sticker page.

## Acceptance checks (from the brief)

```
cd <repo> && pwd                                  # the silah clone
uv run pytest -q                                  # ends: N passed
uv run python contract/check.py fixtures/bundle/  # CONTRACT OK: <n> files, fixture=true   (after part B)
uv run python contract/check.py data/             # CONTRACT OK: <n> files, fixture=true   (after part B)
uv run python -m funnel.standin --out /tmp/silah-a && uv run python -m funnel.standin --out /tmp/silah-b && diff -r /tmp/silah-a /tmp/silah-b && echo IDENTICAL
grep -rEn "(971|05)[0-9]{7,}" --include=*.json . | grep -v 971000000000 | wc -l   # 0
test ! -e private/registry.json && echo NO-PRIVATE-FILE
git status --short                                # empty
```

## Steps

- [ ] Root files: README.md, LICENSE-PENDING.md (D-05 unanswered), .gitignore, pyproject.toml, .env.example, uv.lock
- [ ] docs/: STRATEGY, CONTRACT (v1 frozen), RULES (copy of pack 14), LANES, SOURCES, MODELS
- [ ] Folder READMEs, coordination/, .plan/
- [ ] tests/contract/test_check.py first, watch it fail
- [ ] contract/check.py until it passes; contract/README.md
- [ ] server/app.py, Dockerfile, README; tests/console/test_server_health.py
- [ ] uv run pytest -q; commit "Silah scaffold, contract v1 frozen, checker"
