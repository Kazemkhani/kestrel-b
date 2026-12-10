# Libraries, fonts and pictures Silah uses

The organisers asked every team to list the libraries it used. Every library here is used unmodified, under its own licence, at the version pinned in `uv.lock`. All of Silah's own code was written during the hackathon.

## Python packages (direct dependencies, from `pyproject.toml`, versions as locked in `uv.lock`)

| Package                   | Version | Licence      | What Silah uses it for                                                  |
| ------------------------- | ------- | ------------ | ----------------------------------------------------------------------- |
| fastapi                   | 0.166.0 | MIT          | The small web server: the shop, the order page, the home page           |
| starlette (with fastapi)  | 1.10.0  | BSD-3-Clause | Static files and cookies under FastAPI                                  |
| uvicorn                   | 0.56.0  | BSD-3-Clause | Runs the server                                                         |
| pydantic                  | 2.14.4  | MIT          | Request checking inside FastAPI                                         |
| httpx                     | 0.29.0  | BSD-3-Clause | Calls to the speech and language services in the voice-to-shop pipeline |
| pillow                    | 13.0.0  | MIT-CMU      | Product photos                                                          |
| qrcode                    | 8.2     | BSD-3-Clause | The sticker's code                                                      |
| google-genai              | 3.8.0   | Apache-2.0   | The voice-to-shop pipeline (`onboard/`)                                 |
| google-cloud-storage      | 3.18.0  | Apache-2.0   | The deploy's registry and media                                         |
| google-cloud-texttospeech | 2.38.0  | Apache-2.0   | Listed as a text-to-speech fallback                                     |

The shipping test prices at `/ship-quote` list their own in `shipping/LIBRARIES.md`.

Test tools (dev group): pytest 9.2.0 (MIT), playwright 1.65.3 (Apache-2.0, with Chromium for the browser gates).

## Fonts (in `web/shop/fonts/`, each with its licence file)

| Font                                                    | Licence                                                | Use                          |
| ------------------------------------------------------- | ------------------------------------------------------ | ---------------------------- |
| Noto Sans (Latin and Cyrillic subsets, variable weight) | SIL Open Font License 1.1 (`OFL-noto-sans.txt`)        | Every Latin and Russian line |
| Noto Sans Arabic (variable weight)                      | SIL Open Font License 1.1 (`OFL-noto-sans-arabic.txt`) | Every Arabic and Urdu line   |

Hindi, Malayalam and Chinese are drawn by the phone's own font.

## Pictures (in `web/shop/art/`, the team's own)

Stills from Team Visionary's own claymation film for Silah (December 2026), cropped and saved as WebP at 640 and 1200 pixels wide for the design pass: Umm Hamad at her stall (home page), the stall and its lantern thread (shop page), the box with its green sticker (order page). Each is captioned on the page as a still from our clay film, never as a real seller. The Silah mark is drawn in code (`server/shop.py`) from the sticker (`field-kit/STICKER/sticker_v2.py`).
