# Libraries, fonts and pictures Silah uses

The organisers asked every team to list the libraries it used. Every library here is used unmodified, under its own licence, at the version pinned in `uv.lock`. Silah's own code was written during the hackathon; the phone agent's shape comes from our Track 1 entry, as said below.

## Python packages (direct dependencies, from `pyproject.toml`, versions as locked in `uv.lock`)

| Package                   | Version | Licence      | What Silah uses it for                                                  |
| ------------------------- | ------- | ------------ | ----------------------------------------------------------------------- |
| fastapi                   | 0.166.0 | MIT          | The small web server: the shop, the order page, the home page           |
| starlette (with fastapi)  | 1.10.0  | BSD-3-Clause | Static files and cookies under FastAPI                                  |
| uvicorn                   | 0.56.0  | BSD-3-Clause | Runs the server                                                         |
| pydantic                  | 2.14.4  | MIT          | Request checking inside FastAPI                                         |
| httpx                     | 0.29.0  | BSD-3-Clause | Calls to the speech and language services in the voice-to-shop pipeline |
| pillow                    | 13.0.0  | MIT-CMU      | Product photos                                                          |
| qrcode                    | 8.2     | BSD-3-Clause | Installed, not used by the code in this repository. The sticker sheet is drawn outside it |
| google-genai              | 3.8.0   | Apache-2.0   | Words and translation in voice to shop and the phone shop (`onboard/`)  |
| google-cloud-storage      | 3.18.0  | Apache-2.0   | The live service's private records, sellers' pages and events           |
| google-cloud-texttospeech | 2.38.0  | Apache-2.0   | Installed, not used: there is no such fallback in the code              |

The delivery-price page, which no page links to, lists its own in `shipping/LIBRARIES.md`.

Test tools (dev group): pytest 9.2.0 (MIT), playwright 1.65.3 (Apache-2.0, with Chromium for the browser gates), hypothesis 6.177.3 (MPL-2.0, many invented prices, tokens and request bodies).

## Team code reused from this hackathon

| What | Where it came from | Used for |
| ---- | ------------------ | -------- |
| The Saqi phone line (ElevenLabs agent as code, Twilio outbound call, voices for 8 kHz phone audio) | Team Visionary's own Track 1 repository, `Kazemkhani/kestrel-a`, folder `phone/` (written during this hackathon) | The Silah seller line (`m3/elevenlabs/silah-seller-line/`, `m3/tools/agentctl.py`) copies its agent shape, models, voices and call limits; `server/calls.py` places an outbound call the way `phone/call.py` does |

## Browser code

None that is not our own. GSAP and Rough Notation, used by the home page of 10 to 22 December 2026, left the repository on 23 December with the page that used them.

Check tools, not shipped: Lighthouse (Apache-2.0, through `npx lighthouse`) for the mobile performance and accessibility scores; ffmpeg (LGPL) to turn the scroll-through recording into MP4; fontTools and uharfbuzz (MIT) once, to shape the mark's words into paths.

## Fonts (in `web/shop/fonts/`, each with its licence file)

| Font                                                    | Licence                                                | Use                          |
| ------------------------------------------------------- | ------------------------------------------------------ | ---------------------------- |
| Noto Sans (Latin and Cyrillic subsets, variable weight) | SIL Open Font License 1.1 (`OFL-noto-sans.txt`)        | Russian, and Latin body text on those same pages |
| Noto Sans Arabic (variable weight)                      | SIL Open Font License 1.1 (`OFL-noto-sans-arabic.txt`) | Every Urdu line, and Arabic body text on the sellers, `/twin`, Runner and notice pages |
| Rubik (Latin and Arabic subsets, variable weight)       | SIL Open Font License 1.1 (`OFL-rubik.txt`)            | Everything on the home, shop, order and hall pages; headlines, buttons and prices elsewhere (why in `docs/DESIGN.md`) |

Hindi, Malayalam and Chinese are drawn by the phone's own font.

## Pictures (in `web/shop/art/`, the team's own, made with AI)

Stills from Team Visionary's own claymation-style film for Silah (December 2026), cropped and saved as WebP at 640 and 1200 pixels wide: Umm Hamad at her shop, Sara scanning at home, the box with its green sticker; eight frames of the car leaving, from the film's own take, as one strip; and the sticker itself (`sticker-360.webp`), rendered from `field-kit/STICKER/sticker_v3.py` (the felt-green design, drawn from `web/shop/brand/mark.svg`). The phone on the table in four poses (`phone-rest`, `phone-up`, `phone-tilt`, `phone-glow`) is from the same film. Two things were changed in the stills by code on 23 December 2026: in `umm-hamad-shop-*` and `umm-hamad-face-*` the band of hair under her shayla is covered with the shayla's own cloth, copied from the same picture, and in `phone-glow-*` the unfinished green screen became a lit screen with the Silah mark. On 24 December 2026 the plain green felt in `box-sticker-*` and `sara-scan-*` was given the sticker's own design by code: the drawing of `server/stage.py` for the sample shop, laid on the felt. No Emirati woman has approved her picture yet. Each is described as a still from our clay film, never as a real person. The Silah mark is `web/shop/brand/mark.svg`, drawn from the sticker's code, its words shaped from Noto Sans Arabic and Noto Sans into paths.

## AI tools

| Tool | What it made or does |
| --- | --- |
| Google Veo 3.1 and Gemini 3 Pro Image (Vertex AI) | The clay-style stills on the site, cut from the team's own earlier film (no longer on the site). Nobody modelled or filmed clay |
| Google Veo and Gemini (Vertex AI), ElevenLabs voice | The film of 19 December (release `film-2026-12-19`). The people in it are not real |
| Gemini 2.5 Flash Image (Vertex AI) | The sample shop's four product pictures (`fixtures/inputs/voice/S-00/pictures.json`) |
| Models the product itself calls | `docs/MODELS.md` |
| ElevenLabs voices | The sample shop's voice note and the shop read aloud: library and premade voices, never a real person's cloned voice |
| Claude Code (Anthropic) | Helped write the code and the first drafts of the words, in sessions run by the team |

## The one photograph that is not ours (in `web/shop/photo/`)

| File | What | Source | Credit on the page | Use |
| --- | --- | --- | --- | --- |
| `hbz-portrait-360.webp`, `-720.webp`, `-360.avif`, `-720.avif` | WAM's official portrait of H.H. Sheikh Hamdan bin Zayed Al Nahyan, Ruler's Representative in Al Dhafra Region, published 1 Dec 2026 with a caption naming him | https://www.wam.ae/en/article/c3j6xbi-hamdan-bin-zayed-eid-etihad-renews-responsibility (image https://assets.wam.ae/resource/b3f09by41ka1sbgpo.jpg) | "Photo: WAM, official portrait", and line 11 of the Sources drawer | Authorised for this site by Amir Kazemkhani on 10 Dec 2026. Resized only (Pillow, Lanczos): never cropped, filtered, retouched, cut out, generated, clay-styled or animated beyond a fade; no words, mark or product over it. WAM's terms are silent on photos (treat as all rights reserved); anything beyond this student prototype needs WAM's written permission. Recorded in `tatweer/story/images/SOURCES.md`. |
