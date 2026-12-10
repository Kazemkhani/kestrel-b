# Silah design

How this site applies the team's doctrine (`docs/DESIGN-DOCTRINE.md`). Rewritten on 10 December 2026 for the immersive pass (`wp/immersive`): Amir found the earlier pages basic and text-heavy ("I just want to skip it").

## Principles

1. **One idea per screen, one accent, one picture at most.** The home page is a scroll story; every chapter is a screen with a few words and one moving picture.
2. **Show, don't write.** The product appears as itself: the stand-in seller's voice note, her shop in seven languages, the sticker, the scan, the Arabic order, the carriers' prices. All of it is the product's own output, made by the server at render time (`server/home.py`), so the story cannot drift from what the product does.
3. **Arabic and English are equal.** `/?lang=ar` and `/sellers?lang=ar` are whole right-to-left pages; the shop has seven languages.
4. **Never alarm, never guess.** Every honesty note stays, gathered into one small, calm "About this prototype" panel near the end of each page instead of paragraphs across it. The stand-in band stays at the top. Every number carries its source, beside it and in the panel.

## The brand, and the one place to swap it

Silah has no final brand yet. Until it does, it wears the Team Visionary family (the Saqi brand kit's palette and rules) with its own mark: two clay dates tied at their tips by one thread with a knot, beside صِلة and SILAH, as on the sticker.

Everything brand-specific is in `web/shop/brand/`:

| File        | Holds                                                                                                                                                                                                                                                                                                        | To swap                                                                                  |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| `mark.svg`  | The mark, drawn: the dates, thread and knot from the sticker's code (`field-kit/STICKER/sticker_v2.py`), the words shaped into paths from Noto Sans Arabic 700 and Noto Sans 600, so they are never retyped. Its parts are named for the animation: `m-date-l`, `m-date-r`, `m-thread`, `m-knot`, `m-words`. | Replace the file; keep the part names if the new mark should animate the same way.       |
| `brand.css` | The palette, **the one accent** (`--accent`, now Frond Green), the display face (`--font-display` and its `@font-face`), the motion tokens and the shapes.                                                                                                                                                   | Change the tokens. `shop.css` reads the tokens and never names the accent or a face (a test checks the accent). |

`server/brand.py` reads the folder and gives every page the same header, the motion switch and the About panel.

## Colour (the Team Visionary family)

| Token                    | Hex     | Use                                                                              |
| ------------------------ | ------- | -------------------------------------------------------------------------------- |
| `--paper`                | #F7F3EC | Every background                                                                 |
| `--raised`               | #FCFAF6 | Surfaces that hold things                                                        |
| `--palm`                 | #193F38 | Text; and the night chapters (the pain, the AI) as a background, with Paper text |
| `--accent` (Frond Green) | #486E4E | The one accent: the call to action, the chosen product, the current language     |
| `--sand`                 | #CA824B | The dates and shapes; never text                                                 |
| `--sand-ink`             | #9C5E2E | Sand that carries words: the band, kickers, the mark's words                     |
| `--sand-light`           | #E2AD7C | Lantern light on the night chapters: the big number, the AI chip                 |

## Type: the display face is Rubik

Six faces were set beside the mark at headline size, in English and Arabic, with the 700,000 number (Readex Pro, Rubik, Alexandria, Baloo Bhaijaan 2, El Messiri, Cairo). **Rubik** was chosen:

- Its corners are slightly rounded, like clay pressed by a thumb: it carries the warmth of the two clay dates without turning childish.
- Its Arabic is sturdy and has the same soft terminals, and at 700 it sits with the mark's صِلة (Noto Sans Arabic 700) as one family.
- It is compact: "Order again from the stall you met." sets in two lines at 36 px on a 390 px phone; Readex Pro and Alexandria are wider and broke it into three.
- Its figures are confident at 68 to 112 px ("700,000+").
- The others: Baloo Bhaijaan 2 is warm but reads as a children's brand next to an older seller; El Messiri is elegant but thin and formal at display sizes; Cairo is condensed and very common; Readex Pro and Alexandria are cooler and geometric.

Rubik (SIL Open Font License, `web/shop/fonts/OFL-rubik.txt`) is used for headlines, the big number, buttons, prices and product names only. Noto Sans and Noto Sans Arabic stay for body text. Sizes on a phone: the hero 36 px (Arabic 34), chapter headlines 32 (Arabic 30), body 17 (Arabic 18, line height 1.8). On a laptop the headlines grow to 52 to 84 px.

## Motion

The brand's rhythm is "on twos": 12 frames a second, held poses, stepped. Key moments step; everything else is a short calm ease. Tokens in `brand.css`:

| Token        | Value     | Use                                                         |
| ------------ | --------- | ----------------------------------------------------------- |
| `--frame`    | 83.333 ms | One held pose (12 fps)                                      |
| `--t-tap`    | 120 ms    | Touch feedback: a pressed control sinks to `--press` (0.97) |
| `--t-quick`  | 240 ms    | A control changing state                                    |
| `--t-calm`   | 480 ms    | A screen's content arriving (rises `--rise`, 18 px)         |
| `--t-arrive` | 2400 ms   | The mark's whole arrival, as in the brand kit               |

What moves, and what it means:

| Where                                    | What                                                                                                                                                                             | Meaning                                            |
| ---------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| Hero                                     | The left date falls and lands (one squash frame), then the right; the thread draws between their tips in six steps; the knot pulls tight; the words settle. Once, never looping. | The tie                                            |
| The pain (pinned, 3.4 screens of scroll) | 700,000 counts up in 12 held steps; then eight frames of our clay film's car drive away as you scroll; then Umm Hamad's lanterns dim in five held steps                          | The visitors come, leave, and the stall goes quiet |
| Voice note                               | The waveform steps; the stand-in voice note plays on tap                                                                                                                         | Her voice                                          |
| Seven languages                          | The shop changes language every 1.4 s while in view; tap a language to hold it                                                                                                   | Every visitor reads it in their own language       |
| Sticker                                  | Drops onto the box lid in held steps, one squash frame                                                                                                                           | It goes home on every box                          |
| Scan, order, shipping                    | A scan line sweeps; the Arabic message arrives; the four carriers' prices step in                                                                                                | One tap, her phone, the cost                       |
| The AI                                   | The seven languages appear from the AI chip; her words "بخمسة وثلاثين درهم" are underlined, then "35 AED" with a check                                                           | Where the AI is, and how its numbers are checked   |
| The season                               | The thread draws and five dates drop onto it                                                                                                                                     | Five festivals, one tie                            |
| Between pages                            | The mark stays; the page fades and rises (the browser's cross-page view transitions)                                                                                             | One world                                          |

With reduced motion nothing moves: the pinned beats become three plain screens, every picture shows its final state, and page transitions are off. The pages read fully without JavaScript; a motion switch in the head hides arriving content only while the story script can reveal it, and gives up after three seconds if it never arrives.

The library is Motion 14.14.0 (MIT), used for scroll progress and in-view work (`web/shop/vendor/README.md`). Lenis was not used: smooth-scroll libraries fight the phone's own scrolling on Android.

## The story (home, `/`)

| Chapter                | One line                                                                                                                                                                                   | Picture                                                              |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------- |
| (a) The tie            | "Order again from the stall you met." The call to action, and "For sellers" second                                                                                                         | The mark, tying itself                                               |
| (b) The pain           | 700,000+ visitors in 23 days; then everyone drives home; and the sale ends at the stall                                                                                                    | Festival at night; the car leaving (film frames); Umm Hamad, dimming |
| (c) How Silah works    | Six steps: voice note, shop in seven languages, sticker, scan, Arabic order, delivery price                                                                                                | A drawn phone with the real output; the sticker; Sara scanning       |
| (d) Where the AI is    | AI turns her voice note into a shop in seven languages. Every price is checked against her own words. Nowhere else.                                                                        | A small diagram on the night background                              |
| (e) Why it matters     | Five festivals a year in Al Dhafra, each sourced; the goals and a leader's words go here when the story brief's sourced lines are added to `home.json` (`goals`, `leader`); never invented | The season thread                                                    |
| (f) The call to action | "The tie goes home." See the demo shop                                                                                                                                                     | The lantern thread                                                   |

On a phone, once the first screen has gone, "See the demo shop" stays in reach at the bottom (the dock), and hides at the last screen. On a laptop it sits in the header.

## Pages

- **Shop** (`/s/<n>`): header with the mark and "About"; seven language chips; the stall name in Rubik; "Listen"; her words as a quote; the products with "Where this price comes from" under each; the sticky order button; delivery; her voice; one film still; the About panel (machine translation, stand-in, Silah connects).
- **Order** (`/o/<n>`): the message as it would arrive, in a drawn chat; the English gloss; the order code; back; the box still; the About panel.
- **Shipping test prices** (`/ship-quote`): the form and one row per carrier, each with "test price" and its source line; the About panel.
- **Sellers** (`/sellers`): one picture, "Your stall, on every box.", three steps, the terms, the demo shop.
- **Notices**: the mark, the message in English and Arabic, a way home.

## Pictures

Stills from our clay film, cropped 4:3 and saved as WebP at 640 and 1200 px: the festival at night, Umm Hamad at her stall, Sara scanning, Umm Hamad at home, the lantern thread, the box with its sticker; eight frames of the car leaving as one strip (`car-leaving-8.webp`); the sticker itself. Each is described in its alt text and the About panel says they are film stills, not real people.

## Weight

Under 600 KB a page on first load, including every picture below the fold (the design test scrolls the whole page before measuring). Text is gzipped by the server (`server/delivery.py`); fonts, pictures and the library are cached for a day. Audio loads only when played.

## Checks

`tests/web/test_design.py` opens every page at 390 x 844 and 1440 x 900 (home and sellers in both languages, the shop in both, the order page, shipping), checks no sideways scroll, tap targets of 44 px, picture sizes and alt text, page weight and the honesty lines, saves screenshots to `var/screens/design/`, and on macOS compares them with `tests/web/screens/`. A second test plays the story with motion on and checks the beats, the car frames and the dock. `tests/server/test_home_story.py` checks the words, links, sources, the panel, the swap folder and the delivery rules.
