# Checks of the order templates

`order_ar.txt` is the Arabic order text a visitor sends from their own WhatsApp (pack 04-PRODUCT-SILAH.md section 5.2).

**The Arabic is a draft.** It must be checked by a native Arabic speaker before any sticker is printed or any real order link is switched on (WP-13 step 13). The same holds for every Arabic string in `web/shop/i18n/ar.json` and the stand-in seller's Arabic in `fixtures/inputs/voice/S-00/`.

The number is the order to read them in: what goes on a wall first, then what a buyer sends.

| Template | Checked by (role) | Date | Verdict |
| -------- | ----------------- | ---- | ------- |
| 1. web/shop/call.js: every Arabic line of the hall screen (`/stage`); it goes on a wall | not yet checked | | |
| 1. server/stage.py: the hall screen's three labels (rehearsal, connected and waiting, live call) | not yet checked | | |
| 2. order_ar.txt | not yet checked | | |
| 2. order_ar_nocode.txt (used only if no order code can be made) | not yet checked | | |
| 2. order_ar_items.txt (several products in one order, 23 Dec 2026) | not yet checked | | |
| 3. web/shop/i18n/home.json, Arabic: the home and sellers pages of 23 Dec 2026. First the two headlines ("مكالمة واحدة تصير متجرها." and "إذا رنّ هاتفها، صار عندها متجر."), then the line that reading an order by phone is in rehearsal, and the sellers page's first step | not yet checked | | |
| 4. web/shop/i18n/ar.json (new on 23 Dec 2026: sample, sample_shop, words, language, total, open_wa, her_message, sample_send, no_see) | not yet checked | | |
| 4. web/shop/standin/S-00/voice.json: the voice note's phrases in seven languages | not yet checked | | |
| 4. web/shop/i18n/phone.json, Arabic (new on 23 Dec 2026: st_live, st_close, st_runner, st_declined_sub, step_call, step_sent, form_send, err_changed, err_day) | not yet checked | | |
| 5. server/agent_tools.py, `_first_answer` (spoken when she gives a second, different answer to one request) | not yet checked | | |
| 6. The five other languages (Hindi, Urdu, Malayalam, Russian, Chinese) in `web/shop/i18n/`, all drafts | not yet checked | | |
