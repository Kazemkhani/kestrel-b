# The one-page shop (Silah, Track 2)

Lane 4 (Silah builder). The page a visitor sees after scanning a numbered sticker, and the page shown when they press "Order on WhatsApp" on the stand-in seller.

**STAND-IN DATA, NOT A RESULT.** Everything below is the invented seller S-00 on sticker `000`, which is never printed. No person, stall, product or price on these pages is real. Its order button shows the Arabic order text instead of opening WhatsApp, so nothing is ever sent.

Silah connects a visitor to the seller's own WhatsApp. It does not sell, deliver or take payment.

## Screenshots at phone size (390 by 844)

Taken from the local server on 9 December 2026 with `uv run python scripts/screens_shop.py`. Not live: the public address comes with the Cloud Run deploy (WP-04).

| Shop, English | Shop, Arabic |
| --- | --- |
| ![The stand-in shop in English](screens/s-000-en-390x844.png) | ![The stand-in shop in Arabic](screens/s-000-ar-390x844.png) |

| After "Order on WhatsApp", English | After "Order on WhatsApp", Arabic |
| --- | --- |
| ![The demo-order page in English](screens/o-000-en-390x844.png) | ![The demo-order page in Arabic](screens/o-000-ar-390x844.png) |

## What is on the page

- The stand-in band at the top of every view, in English and Arabic.
- The stall name, the seller's words (her voice note shown as text, because she has not agreed to visitors hearing it), and her delivery sentence.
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

Files: `index.html` (shop), `demo-order.html` (sticker `000` after the button), `notice.html` (unused, closed or unknown sticker), `shop.css`, `shop.js`, `i18n/en.json`, `i18n/ar.json`. The server fills them in `server/shop.py`.

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.
