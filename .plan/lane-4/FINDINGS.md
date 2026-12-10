# Lane 4 findings

Where a brief and reality disagree, and what was done about it.

## 2026-12-09 WP-02 part B
- The brief names one morning file (2026-12-11). The invented events fall on 12 to 14 December, so that file is the "nothing new" case; a second file for 2026-12-13 shows a day with taps. Both are awkward cases on purpose.
- Invented prices are `kind: "simulated"` (invented), not `measured`: no seller stated them.
- Arcs have `to_point: null` with a reason: emirate points come from Natural Earth only after WP-17 reads its terms. No coordinate was typed from memory.

## 2026-12-09 WP-13 unit 1
- The brief says a number outside 000 to 060 returns 404. Contract v1 also reserves 090 to 099 for rehearsals and the hall demo, so those are valid stickers too (unbound ones show "not yet in use"). 061 to 089 and 100 up are 404.
- The server serves dist/site/ when it exists (pack rule). A dist/site/ built before the shop existed served 404 for /shop/shop.css. Added SILAH_SITE=web to force web/ (tests, screenshots, editing pages); gates.sh already deletes dist/ at the start of every run.
- One "Order on WhatsApp" button for the whole page, with the product chosen by radio button (a plain GET form, works without JavaScript), rather than one button per product: pack 04 says "one button".
- /o/<n> for real stickers returns a 503 apology page in unit 1, never a guess and never a wa.me link; unit 3 switches on the redirect.

## 2026-12-10 Shipping test prices
- The brief asks for "LIBRARIES.md"; the repository has none, and root files belong to Lane 1. The list is in shipping/LIBRARIES.md, beside the code it describes.
- The brief asks to record example responses. No sandbox keys exist yet and the Aramex test server did not answer, so the fixtures are documented-shape examples with invented prices, each saying so in its `about` field. A recorder script is in place.
- STRATEGY.md says Silah does not deliver. The page says "Silah does not book, carry or take payment for parcels" and labels every price "test price".
- Tests live in tests/shipping/ (Lane 4) so G3 runs them; pytest only collects tests/.
