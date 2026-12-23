# Checks of the order templates

`order_ar.txt` is the Arabic order text a visitor sends from their own WhatsApp (pack 04-PRODUCT-SILAH.md section 5.2). `order_en_gloss.txt` is its English gloss for judges and is never sent.

**The Arabic is a draft.** It must be checked by a native Arabic speaker before any sticker is printed or any real order link is switched on (WP-13 step 13). The same holds for every Arabic string in `web/shop/i18n/ar.json` and the stand-in seller's Arabic in `fixtures/inputs/voice/S-00/`.

| Template | Checked by (role) | Date | Verdict |
| -------- | ----------------- | ---- | ------- |
| order_ar.txt | not yet checked | | |
| order_ar_nocode.txt (used only if no order code can be made) | not yet checked | | |
| server/agent_tools.py, `_first_answer` (spoken when she gives a second, different answer to one request) | not yet checked | | |
| web/shop/i18n/ar.json | not yet checked | | |
| web/shop/call.js: every Arabic line of the hall screen (`/stage`); it goes on a wall | not yet checked | | |
| server/stage.py: the hall screen's two labels (rehearsal, live call) | not yet checked | | |
