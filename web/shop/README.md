# The one-page shop (Silah, Track 2)

Lane 4 (Silah builder). The page a visitor sees after scanning a numbered sticker, and the page shown when they press "Order on WhatsApp" on the stand-in seller.

**STAND-IN DATA, NOT A RESULT.** Everything below is the invented seller S-00 on sticker `000`, which is never printed. No person, stall, product or price on these pages is real. Its order button shows the Arabic order text instead of opening WhatsApp, so nothing is ever sent.

Silah connects a visitor to the seller's own WhatsApp. It does not sell, deliver or take payment.

## Screenshots at phone size (390 by 844)

Taken from the local server on 10 December 2026, after the brand pass, with `uv run python scripts/screens_shop.py`. Not live: the public address comes with the Cloud Run deploy (WP-04). Since 10 December the stand-in seller is made by voice to shop (`onboard/`) from an invented voice note in a machine voice; every translation is machine made and not yet checked by a native speaker.

| Shop, English | Shop, Arabic |
| --- | --- |
| ![The stand-in shop in English](screens/s-000-en-390x844.png) | ![The stand-in shop in Arabic](screens/s-000-ar-390x844.png) |

| Shop, Hindi | Shop, Urdu | Shop, Malayalam |
| --- | --- | --- |
| ![The stand-in shop in Hindi](screens/s-000-hi-390x844.png) | ![The stand-in shop in Urdu](screens/s-000-ur-390x844.png) | ![The stand-in shop in Malayalam](screens/s-000-ml-390x844.png) |

| Shop, Russian | Shop, Chinese |
| --- | --- |
| ![The stand-in shop in Russian](screens/s-000-ru-390x844.png) | ![The stand-in shop in Chinese](screens/s-000-zh-390x844.png) |

| After "Order on WhatsApp", English | After "Order on WhatsApp", Arabic |
| --- | --- |
| ![The demo-order page in English](screens/o-000-en-390x844.png) | ![The demo-order page in Arabic](screens/o-000-ar-390x844.png) |

## What is on the page

- The stand-in band at the top of every view, in English and Arabic.
- The language switch for seven languages (Arabic, English, Hindi, Urdu, Malayalam, Russian, Chinese); Arabic and Urdu read right to left.
- The stall name, a short description worded from her voice note and approved at the read-back, her voice note (only if she agreed that visitors may hear it; the stand-in's is a labelled machine voice), and her delivery sentence.
- A "listen" button that plays the page read aloud by a labelled machine voice, from committed audio files (stand-in only; the page never calls a provider).
- Each product with its price as a labelled number: value, unit (AED), and whether it is measured or an estimate, with its source. The stand-in prices are invented and say so.
- One button, "Order on WhatsApp". For a real sticker it will open the visitor's own WhatsApp with a ready-written Arabic order and an order code (WP-13 unit 3). For sticker `000` it shows that message instead.
- The page opens in Arabic on a phone set to Arabic, and remembers the visitor's choice. Hindi, Urdu, Malayalam and Tagalog follow in WP-13 unit 2.

**The Arabic is a draft** written by an AI session. A native Arabic speaker checks every Arabic string before any sticker is printed or any page is shown to a seller or visitor; the record goes in `server/templates/CHECKS.md`. Until then the Arabic view says "Machine translated, not yet checked by a native speaker".

## Run it

```
uv sync
OFFLINE=1 SILAH_SITE=web uv run uvicorn server.app:app --port 8080
```

Then open `http://localhost:8080/s/000` (English) or `http://localhost:8080/s/000?lang=ar` (Arabic).

## Look

One calm brand, shared with the Silah sticker; the rules are in `docs/DESIGN.md`. Paper background (#F7F3EC), Deep Palm text (#193F38), Liwa Sand (#CA824B) for shapes only, Sand Ink (#9C5E2E) where sand carries words (the stand-in line, the mark's words), and Frond Green (#486E4E) as the one accent: the WhatsApp button, the chosen product, the current language. The Silah mark (two clay dates tied by one thread, beside صِلة and SILAH) heads every page. Type is Noto Sans and Noto Sans Arabic, served from `fonts/` (SIL Open Font License, text beside the files); Hindi, Malayalam and Chinese use the phone's own font. The products sit in one raised list, each row one tap target, and on a phone the order button stays at the bottom of the screen while the list is in view. Each price's estimate and source fold behind "Where this price comes from". One still from our clay film per page (`art/`), captioned as a still, never as the seller. The home page at `/` (`home.html`) explains Silah to visitors and sellers in English and Arabic.

Files: `index.html` (shop), `demo-order.html` (sticker `000` after the button), `notice.html` (unused, closed or unknown sticker), `seller.html` (the seller's private page, `/seller/<token>`, Arabic first), `shop.css`, `shop.js`, `i18n/en.json`, `i18n/ar.json`. The server fills them in `server/shop.py`.

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.
