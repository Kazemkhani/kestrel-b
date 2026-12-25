# Silah design

How this site applies the team's doctrine (`docs/DESIGN-DOCTRINE.md`). Rewritten on 23 December 2026 for the final design. The design it replaced, a scroll story with an animation library, is in the git history up to `384a454`.

## The two rules every screen keeps

1. **The thread is her voice.** One line runs between Silah's two tied dates and her. It moves with the loudness of a recording that was measured, and lies straight for one that was not. No screen draws a voice print nobody recorded.
2. **Night means we are waiting for her. Day means she said yes.** Deep Palm turns to Sand Light once, as a circle that opens from her face, and only when she has said yes.

And from the doctrine: one idea per screen, one accent, one picture at most; the product shows itself instead of being described; Arabic and English are equal; a sample or a machine voice says that it is one.

## The brand, and the one place to swap it

Silah has no final brand yet. Until it does, it wears the Team Visionary family (the Saqi brand kit's palette and rules) with its own mark: two clay dates tied at their tips by one thread with a knot, beside صِلة and SILAH, as on the sticker.

| File in `web/shop/brand/` | Holds | To swap |
| --- | --- | --- |
| `mark.svg` | The mark, drawn: dates, thread and knot from the sticker's code, the words shaped into paths, so they are never retyped. Its parts are named `m-date-l`, `m-date-r`, `m-thread`, `m-knot`, `m-words` | Replace the file and keep the part names |
| `brand.css` | The palette, **the one accent** (`--accent`), the faces, the motion tokens and the shapes | Change the tokens. No other style names the accent (a test checks it) |

| Token | Hex | Use |
| --- | --- | --- |
| `--paper` | #F7F3EC | Products, forms, lists |
| `--palm` | #193F38 | Night; and text on day and paper |
| `--sand-light` | #E2AD7C | Day; parcel tags at night; the maker's header on the shop |
| `--accent` (Frond Green) | #486E4E | One action on each screen |
| `--sand-ink` | #9C5E2E | The stitching, and sand that carries words |
| `--sand` | #CA824B | The dates and shapes; never words |
| `--teal` (Saqi Teal) | #146D69 | A field |

## Type

**Rubik, for reading text as well as headlines,** in Latin and Arabic, on the home, shop, order and hall pages. It was chosen beside five other faces on 10 December: its corners are slightly rounded, like clay pressed by a thumb, and its Arabic is sturdy enough to sit with the mark. Until 23 December body text was Noto. One family for everything saves an Arabic page the 162 KB of Noto Sans Arabic. The owner has not confirmed this change yet.

- **Urdu is Noto Sans Arabic on every page,** because Rubik lacks ٹ ڈ ڑ ے ہ ھ: WebKit and Firefox changed face inside a word and its letters came apart. `tests/web/test_urdu_engines.py` measures the drawn words in both.
- Russian is Noto Sans. Hindi, Malayalam and Chinese use the phone's own fonts.
- `/sellers`, `/twin`, the Runner's page, the seller's private page and the notices still set body text in Noto (`shop.css`). They move to the same rules after the final.

## Motion

| Moment | Motion | Time |
| --- | --- | --- |
| She said yes (hall, order page) | The day colour opens as a circle from her face | 0.9 s |
| A price is read | A tag drops on its string, her words for the price fall onto it, the number stamps | 0.44, 0.56, 0.28 s |
| The thread | Follows loudness, 26 frames a second at most | while on screen |
| A counter opens, the order bar rises | Stepped, "on twos" | 0.24 to 0.34 s |
| Home: a price tied to her words | The cord draws once, when it comes into view | 0.9 s |

With reduced motion the thread holds one shape, colours change at once and nothing falls. There is no animation library: the site's own scripts are all there is.

## The pages

| Page | Files in `web/shop/` | What to protect |
| --- | --- | --- |
| Home `/` | `home.html`, `home.css`, `home.js`, `call.js`, `call.css`, `thread.js` | One button plays the sample voice note while her shop builds itself, with the hall screen's own code. On the English page a small caption says in English what she is saying. `CALL_STATE` in `server/home.py` sets every line about the call together. It is `coming`; `today` is allowed only with a "## First real call" in `docs/proof/PHONE-LIVE-TESTS.md`, and a test holds the two together |
| Shop `/s/<n>` | `index.html`, `shop-v2.css`, `shop.js` | On the first screen of a 360 x 640 phone, in seven languages: her face, name and voice, and all four products with price and plus. The order bar appears only when something is chosen, and with text at twice the size it stays under a third of the screen. While she speaks, nothing below her moves |
| Sample order `/o/000` | `demo-order.html`, `order.css`, `order.js` | The list, the total, Open WhatsApp, then, if she has no WhatsApp, "Silah calls her", then the Arabic message. For a visitor the call is shown on `/twin`. On our own laptop (`server/demo.py`) one tap is a real order and Silah calls about it. Then night: Silah does not see the chat. A real sticker goes straight to her WhatsApp |
| Phone order, form and page `/o/<n>`, `/o/<code>` | `order.html`, `order.css`, `order.js` | Each mistake under its own field, in the page's language. Night until her yes; then نعم is the largest thing. "Silah calls her" gets a time only if the call log holds a call after the order. If a price or a product changed while the buyer's page was open, nothing is sent or stored: the list is shown again with one line that says so. The order page asks every 3 seconds for ten minutes, then every 30 seconds, and draws her answer in place only when something changed; without scripts it still reloads itself every 30 seconds |
| Hall screen `/stage` | `stage.html`, `stage.css`, `stage.js`, `call.js`, `call.css`, `thread.js` | See below |
| Sellers, `/twin`, Runner, seller's page, notices, `/ship-quote` | `shop.css`, `phone.css`, `twin.js` | The design of 16 December, kept until after the final |

**A shop made on the phone** has no photographs. The Arabic name of the product, which she heard read back and approved, fills the picture's place. Her raw words never do: she did not hear those read back. Its order is one product with a quantity, because Silah reads her one product for each order.

**Any seller but the sample** has the first letter of her shop's name in place of a face. No photograph of a seller is ever shown.

## The hall screen

One phone call on a wall, at 1920 x 1080; the same files serve a laptop and a phone. Every text on the wall is at least 26 px.

- **Rehearsal**, `/stage`: the sample seller, at the pace of her voice note. "Rehearsal. Sample seller, machine voice." is on screen from first to last. Space or R starts it, keys 1 to 7 jump to a scene.
- **Live**, `/stage#<key>`: one seller's call, only after a teammate runs `python -m server.stage open ... --she-agreed`. No sample scene can cover it. Its key belongs to that one opening. The foot says "Connected. Waiting for her call." while the key works and nothing has happened, and "Live call. She agreed to this screen." from the first ring. A refused key takes everything of hers off the wall, shows no such line, and tells the presenter "This key does not work. Open the stage again."
- **Of her words, only three things reach the wall** (`server/wall.py`): each product's name, its unit and its price, in one phrase of at most ten words. What stands between them is shown as "…". The rest of what she said never enters the feed or the screen's file. Anything like a telephone number, in digits or in words, is blanked by the server and again by the page.
- **Keys, live:** A she answered (also from the resting picture, for a call started by hand), X it did not go through, or it ended, at any time before her yes. Shift+R twice opens the rehearsal in place, with no network.
- **Sound.** Safari plays her voice only if the sound was started inside the key press or tap, so it is. If a browser still refuses, the corner says "No sound. Press S to hear her." Present in Chrome: Playwright's WebKit was tried on 23 December, Safari itself was not.
- **The ring, rehearsal only.** The clay phone rings aloud in time with its jumps until she answers. The sound is drawn by code (`chime` in `stage.js`), as loud as her voice. In a live call her own phone rings, so the screen stays silent.
- **Captions, rehearsal only.** While the sample voice speaks, its English stands in one small quiet line at the foot, phrase by phrase, from `web/shop/standin/S-00/voice.json`.
- A real seller's words are never shown as live captions: they reach the server once, when the agent asks for the draft shop. While she talks the wall says "Her words land here once she has finished." Her yes always waits until her words have been played.
- The screen never costs her the call: it never waits for her words to be stored, and at most 0.3 seconds for each later event.

## Pictures

Stills from our clay film, saved as WebP. `umm-hamad-shop-*` and `umm-hamad-face-*` are the only pictures of Umm Hamad: the band of hair in the film's stills is covered with her shayla's own cloth. **No Emirati woman has approved her picture yet.** Every picture is described in `LIBRARIES.md`.

## Never bring back

Amir banned the generic layout for good on 10 December (`docs/DESIGN-DOCTRINE.md` section 7): cream cards, a coloured edge bar beside a quote, small-caps labels over headings, a "Source:" line in the page. `tests/server/test_home_story.py` keeps it out. A number carries a small numbered seed that opens its source, and the same sources are listed in one Sources drawer at the foot. Honesty is one small footer line on each page.

**The sticker** is a Frond Green felt disc with a stitched ring, the code on a paper window with the thread tied round it, and the number on a Sand Light tab. `server/stage.py` draws it for the wall, so its code stays sharp at any size.

## Checks

- `tests/web/test_design.py` opens the pages at 390 x 844 and 1440 x 900: no sideways scroll, controls of at least 44 px, sizes and alt text on pictures, under 600 KB a page, the honesty line. On macOS it compares each page with its picture in `tests/web/screens/`.
- `tests/web/test_stage.py`, `test_shop_pages.py`, `test_order_pages.py` use the pages as a presenter and a buyer would; `tests/phone/test_stage_screen.py` runs the real server code into the real wall.
- **Not checked by any test:** the Arabic and the five other languages by a person who speaks them (`server/templates/CHECKS.md`), a real phone, Safari on an iPhone, a projector, a microphone, a screen reader.
