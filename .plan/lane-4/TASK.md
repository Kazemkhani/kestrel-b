# Lane 4 task

WP-13 Sticker page and wa.me flow, unit 1 (the Thursday part, for Check-in 2). 2026-12-09 (UAE), Claude Code (Opus 5.5) working for Amir, covering Lane 4 because the Lane 4 teammate has not started.

Goal: the shop page /s/000 for the stand-in seller S-00, in Arabic and English, phone-first, labelled STAND-IN DATA, NOT A RESULT, whose order button shows the Arabic order text (demo-order page) instead of opening WhatsApp. Runs on the local server and passes the gates. Phone-size screenshots from the local server committed in web/shop/screens/ with web/shop/README.md, the Check-in 2 fallback link while the Cloud Run deploy (WP-04) waits for Amir.

## Acceptance checks (from the brief)

```
uv run python -m funnel.standin                     # exits 0 with STANDIN OK
uv run python contract/check.py data/               # CONTRACT OK: <n> files, fixture=true
uv run pytest -q tests/server tests/web             # "<n> passed", no "failed"
OFFLINE=1 uv run uvicorn server.app:app --port 8080 &
curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/s/000              # 200
curl -s localhost:8080/s/000 | grep -c "STAND-IN DATA, NOT A RESULT"      # 1 or more
curl -s "localhost:8080/o/000?p=dates-1kg" | grep -c "wa.me"              # 0
curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/s/061              # 404
grep -rEn "[0-9]{9,}" web/shop server | grep -v 971000000000 | wc -l       # 0
bash scripts/gates.sh                               # ALL GATES PASS
```

## Steps

- [ ] tests/server/test_shop.py, tests/server/test_order.py first; watch them fail
- [ ] server/registry.py, server/catalogue.py, server/order.py, server/shop.py; /s/{n}, /o/{n}, /version.json in server/app.py
- [ ] server/templates/order_ar.txt, order_en_gloss.txt, CHECKS.md (Arabic not yet checked)
- [ ] web/shop/index.html, shop.css, shop.js, demo-order.html, i18n/ar.json, i18n/en.json
- [ ] tests/web/test_shop_pages.py (Playwright, 390x844 and 1280x720, zero console errors)
- [ ] Lane 1: add the routes to scripts/routes.txt; scripts/screens_shop.py for the committed phone screenshots
- [ ] acceptance checks; commit; screenshots and web/shop/README.md; commit
- [ ] closeout in .plan/lane-4/PROGRESS.md, hand-off line asking Lane 1 for the deploy

Not in unit 1 (units 2 and 3, Friday): hi, ur, ml, tl; navigator.language beyond Arabic; the emirate question; shipped fonts; the /o/ redirect to wa.me for real stickers; the two-phone check; the native speaker's check.
