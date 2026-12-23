# Silah design

> **What changed later wins.** On 16 December the band, the About panel and the notes left every page (one footer line stays, and the Sources drawer). On 23 December the carriers' prices left the home page and the shop, the sample voice note began to say it is a machine voice, and the twin became the basic-phone route only. Sections below that describe those things are the history of the design.

How this site applies the team's doctrine (`docs/DESIGN-DOCTRINE.md`). Rewritten on 10 December 2026 for the immersive pass (`wp/immersive`): Amir found the earlier pages basic and text-heavy ("I just want to skip it").

## Principles

1. **One idea per screen, one accent, one picture at most.** The home page is a scroll story; every chapter is a screen with a few words and one moving picture.
2. **Show, don't write.** The product appears as itself: the stand-in seller's voice note, her shop in seven languages, the sticker, the scan, the Arabic order. All of it is the product's own output, made by the server at render time (`server/home.py`), so the story cannot drift from what the product does.
3. **Arabic and English are equal.** `/?lang=ar` and `/sellers?lang=ar` are whole right-to-left pages; the shop has seven languages.
4. **Never alarm, never guess.** One honesty line at the foot of each page, and a label on anything that is a sample or a machine voice. Every number carries its source, beside it and in the Sources drawer.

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
| `--sand-light`           | #E2AD7C | Lantern light on the night chapters: the big number, the AI chip; a field (Deep Palm text) |
| `--teal` (Saqi Teal)     | #146D69 | A field: the leader's chapter, the scan step (Paper text, 5.6:1)                 |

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
| Scan, order | A scan line sweeps; the Arabic message arrives | One tap, her phone                       |
| The AI                                   | The seven languages appear from the AI chip; her words "بخمسة وثلاثين درهم" are underlined, then "35 AED" with a check                                                           | Where the AI is, and how its numbers are checked   |
| The season                               | The thread draws and five dates drop onto it                                                                                                                                     | Five festivals, one tie                            |
| Between pages                            | The mark stays; the page fades and rises (the browser's cross-page view transitions)                                                                                             | One world                                          |

With reduced motion nothing moves: the pinned beats become three plain screens, every picture shows its final state, and page transitions are off. The pages read fully without JavaScript; a motion switch in the head hides arriving content only while the story script can reveal it, and gives up after three seconds if it never arrives.

The libraries are GSAP 3.15.1 with ScrollTrigger, SplitText and DrawSVG (GreenSock's no-charge licence) and Rough Notation 0.5.1 (MIT), self-hosted (`web/shop/vendor/README.md`). Motion was removed on 10 Dec 2026 so there is one animation library. Lenis was not used: smooth-scroll libraries fight the phone's own scrolling on Android.

## The home page since 23 December 2026 (this replaces the story below)

Seven fields, about five phone screens, with no animation library. Files: `web/shop/home.html`, `home.css`, `home.js`, `server/home.py`, the words in `i18n/home.json`, and the hall screen's own `call.js`, `call.css` and `thread.js`.

1. **The phone.** One button plays the sample voice note while her shop builds itself in place. "Rehearsal. Sample seller, machine voice." stays on the picture from first to last, and it ends at a button to her shop.
2. **700,000+ visits**, then everyone drives home. The number carries its source.
3. **One price tied to the words that made it**, and where the AI is.
4. **The sticker.** 5. **The scan**, with seven ways into her shop. 6. **The leader's words**, with their real occasion. 7. **Free. No commission.**

- **One setting says how far the call has got:** `CALL_STATE` in `server/home.py` changes the headline, the note, the label and the sellers page's first step together. It is `coming`. Set it to `today` only in the commit that adds "## First real call" to `docs/proof/PHONE-LIVE-TESTS.md`; a test holds the two together. Reading her an order by phone stays "in rehearsal" whatever it says.
- **Type here is Rubik throughout** (`base.css`), text as well as headlines.
- **Changed from the prototype on purpose:** on a laptop the cord goes round her sentence, not across it; the shop that opens on a laptop has its button too; if the voice note cannot load, the first screen comes back; the order read by phone is said to be in rehearsal.
- **Gone from this page:** the film, the two phones (`/twin` keeps its own address), the three programme stamps, the five-festival season, the hotel and repeat-customer numbers.
- **Not checked:** the Arabic, by a native speaker; the picture of Umm Hamad, by an Emirati woman.

## The story (home, `/`), 10 to 22 December 2026

| Chapter                | One line                                                                                                                                                                                   | Picture                                                              |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------- |
| (a) The tie            | "Order again from the stall you met." The call to action, and "For sellers" second                                                                                                         | The mark, tying itself                                               |
| (b) The pain           | 700,000+ visitors in 23 days; then everyone drives home; and the sale ends at the stall                                                                                                    | Festival at night; the car leaving (film frames); Umm Hamad, dimming |
| (c) How Silah works    | Five steps: voice note, shop in seven languages, sticker, scan, Arabic order                                                                                                | A drawn phone with the real output; the sticker; Sara scanning       |
| (d) Where the AI is    | AI turns her voice note into a shop in seven languages. Every price is checked against her own words. Then the other places AI is used.                                                                        | A small diagram on the night background                              |
| (e) Why it matters     | Five festivals a year in Al Dhafra, each sourced; the goals and a leader's words go here when the story brief's sourced lines are added to `home.json` (`goals`, `leader`); never invented | The season thread                                                    |
| (f) The call to action | "The tie goes home." See the demo shop                                                                                                                                                     | The lantern thread                                                   |

On a phone, once the first screen has gone, "See the demo shop" stays in reach at the bottom (the dock), and hides at the last screen. On a laptop it sits in the header.

## Pages

- **Shop** (`/s/<n>`), **order** (`/o/<n>`), **phone order form and order page** (`/o/<n>`, `/o/<code>`): replaced on 23 December 2026, see the last section of this file.
- **Shipping test prices** (`/ship-quote`, switched off on the site): the form and one row per carrier, each with "test price" and its source line; the About panel.
- **Sellers** (`/sellers`): one picture, "Your stall, on every box.", three steps, the terms, the demo shop.
- **Notices**: the mark, the message in English and Arabic, a way home.

## Pictures

Stills from our clay film, cropped 4:3 and saved as WebP at 640 and 1200 px: the festival at night, Umm Hamad at her stall, Sara scanning, Umm Hamad at home, the lantern thread, the box with its sticker; eight frames of the car leaving as one strip (`car-leaving-8.webp`); the sticker itself. Each is described in its alt text and the About panel says they are film stills, not real people.

## Weight

Under 600 KB a page on first load, including every picture below the fold (the design test scrolls the whole page before measuring). Text is gzipped by the server (`server/delivery.py`); fonts, pictures and the library are cached for a day. Audio loads only when played.

## Checks

`tests/web/test_design.py` opens every page at 390 x 844 and 1440 x 900 (home and sellers in both languages, the shop in both, the order page, shipping), checks no sideways scroll, tap targets of 44 px, picture sizes and alt text, page weight and the honesty lines, saves screenshots to `var/screens/design/`, and on macOS compares them with `tests/web/screens/`. A second test plays the story with motion on and checks the beats, the car frames and the dock. `tests/server/test_home_story.py` checks the words, links, sources, the panel, the swap folder and the delivery rules.

## Art direction (10 December 2026): banned generic layout, and what replaced it

Amir saw the "Why it matters" chapter (a cream quote card with a left border, an uppercase label and a "Source: WAM" line, then three "Goal:" / "How Silah serves it:" cards) and banned the pattern for good (`docs/DESIGN-DOCTRINE.md` section 7). Every page was audited; `tests/server/test_home_story.py::test_no_banned_generic_pattern_comes_back` keeps it out.

**Fields.** Every chapter is a full-bleed field from the whole palette (`.field` with `paper`, `sand`, `sandlight`, `frond`, `teal`, `sandink`; the night chapters stay Deep Palm). Each field sets its own ink so text meets contrast: Deep Palm on Paper, Sand and Sand Light; Paper on Frond, Teal, Sand Ink and Deep Palm. Liwa Sand carries large text only (3.8:1).

| Home chapter | Field | What it shows |
| --- | --- | --- |
| The tie | Paper | The mark tying itself |
| The pain | Deep Palm | 700,000+ as large as the phone allows; the car; the quiet stall |
| How Silah works | Liwa Sand title, then Paper, Sand Light, Frond, Teal, Paper | Each step its own field with its number drawn large in outline |
| Where the AI is | Deep Palm | Her spoken price circled by hand (Rough Notation), the price the shop shows underlined |
| His words | Saqi Teal | WAM's official portrait (whole, credited), his name and office, then the words revealed one by one as you scroll (SplitText), the key phrase in Sand Light and underlined by hand once it has arrived. English verbatim from WAM; Arabic the official Arabic release, verbatim. Cut only at the start |
| Three public goals | Paper | Three perforated stamps (Sand Light, Frond, Teal), each with a drawn picture, a few of the programme's own words, its name and one line on how Silah helps; the "not part of these programmes" line under them |
| The season | Frond | The thread and five dates dropping onto it |
| The call | Sand Light | The lantern thread under an arch, "The tie goes home." |

**The tie.** One thread with a knot is drawn across the top of every chapter (DrawSVG, scrubbed by the scroll, in 12 held steps), so the chapters read as one piece tied together.

**Sources.** A number carries a small numbered seed beside it that opens its source; the same sources are numbered in one Sources drawer (`<details>`) at the foot, under the About notes. No "Source:" lines in the page.

**Other pages.** The sellers page's steps are three numbered fields and its terms are said large on Deep Palm; the shop's stall name sits on a Sand Light field stitched along its foot like the felt sticker, and its products are a plain list (the chosen one washed in Sand Light, no coloured edge bar); the shipping prices sit large on a Sand Light field. The About band is a full-width band at the foot, never a card.

**Speed.** GSAP, Rough Notation and `art.js` load after the page has loaded, when the browser is idle (`story.js` adds them from its `data-art` list), so the first screen never waits for them; the stand-in band and the language link use the display face, which has Arabic, so the first screen never waits for the 166 KB Arabic body face. Lighthouse mobile, local server, 10 Dec 2026: home 90 / accessibility 100, Arabic home 93 / 100, sellers 93 / 100, shop 90 / 100, order 95 / 100, shipping 94 / 100 (the previous design's home scored 89 on the same setup).

**The sticker.** `field-kit/STICKER/sticker_v3.py` draws it from `mark.svg`: a Frond Green felt disc as in our film, a stitched ring, the code on a Paper window with the thread from the knot tied round it, the line in Rubik, the number on a Sand Light tab. Every QR is decoded after rendering and must give back its exact URL.

## The real shop and the digital twin (16 December 2026)

Amir found the sample shop fake ("STAND-IN DATA", "Stall S-00, Experimental Market", "not by the seller") and the English too complicated. What changed:

- **The sample shop is Umm Hamad's Dates, Liwa** (fictional; she is the seller in our clay film). Her voice note was written for her and spoken by an ElevenLabs voice-library voice (Gulf Arabic), then run through the real voice-to-shop pipeline (Scribe and Gemini, 16 Dec 2026, recorded in `fixtures/inputs/voice/S-00/model-record.json`). Khalas AED 35 and Fard AED 30 the one-kilo box (inside the research's retail range), date syrup AED 20, luqaimat made to order ("Ask for the price"). Product pictures are clay-style images made with Vertex AI (`pictures.json`).
- **The shop page** opens on her film still, her name large, her words, and "Hear this shop in your language" (a warm introduction in each language). No band, no notes, no provenance folds. One footer line.
- **The order page** shows WhatsApp opening with her Arabic message, ready to send.
- **The digital twin** (`server/twin.py`, `web/shop/twin.js`, `/twin` and on the home page under the hero): her basic phone (a call screen, with what is said as Arabic and English bubbles) and her customer's smartphone (sticker scan, her shop in Malayalam, Hindi or Urdu, the short order form's answer, accepted), in eight steps with autoplay and a step control. Steps 4 and 5 are marked "Works today"; every step that needs a call or a stored order is marked "In testing" (JUDGES.md section 1). Side by side on a laptop; stacked on a phone, the resting phone shrinks, the caption stays at the top and the controls at the bottom. Reduced motion: nothing plays by itself.

## The shop and the order pages (23 December 2026)

Two rules hold on them. The thread is her voice. Night means we are waiting for her; day means she said yes. They use `base.css` with `shop-v2.css` (the shop alone) or `order.css` (the order pages), and `thread.js`; nothing on them reads `shop.css`.

- **Type.** Rubik for reading text as well as headlines, in Latin and Arabic, on these pages. Urdu is set in Noto Sans Arabic on every page (`brand.css`), because Rubik lacks ٹ ڈ ڑ ے ہ ھ: WebKit and Firefox changed face inside a word and its letters came apart. `tests/web/test_urdu_engines.py` measures the drawn words in both.
- **Shop.** On the first screen of a 360 x 640 phone, in seven languages: her face, name and voice, and all four products with price and plus. The order bar appears only when something is chosen. While she speaks, her words in the reader's language take the place of the name and the product she names is underlined; nothing below moves. The wave is the recording's own loudness and the phrase times were measured from it (`web/shop/standin/S-00/voice.json`). A recording nobody has measured gets a straight thread and no moving words.
- **A shop made on the phone** has no photographs: the Arabic name of the product, which she heard read back and approved, fills the picture's place. Her raw words never do: she did not hear those read back. Its order is one product with a quantity.
- **Order by WhatsApp** (the sample): the list, the total, Open WhatsApp, then the Arabic message on her parcel tag. After WhatsApp opens the page turns to night: Silah does not see the chat. A real sticker still goes straight to her WhatsApp.
- **Order by phone:** each mistake is said under its own field, in the page's language. The order page is night until her yes, then the day colour opens once from her face and نعم is the largest thing on it. "Silah calls her" gets a time only if the call log holds a call after the order.
- **Her picture** is `umm-hamad-shop-{640,1200}` and `umm-hamad-face-{232,520}`, with her hair covered. Only the sample shop shows it; any other seller has the first letter of her shop's name.
