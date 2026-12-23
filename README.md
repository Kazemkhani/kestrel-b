# Silah (صِلة, the tie)

**Silah gives a small seller in Al Dhafra an online shop she can run by voice.** A sticker on her box brings the buyer back.

- **See it:** the [sample shop](https://silah.amirkazemkhani.com/s/000) in seven languages, and the [story](https://silah.amirkazemkhani.com/).
- **Read [JUDGES.md](JUDGES.md) first:** what works today, what is simulated, who we met, and what changed since 19 December.
- **Watch:** the [film, 92 seconds](https://github.com/Kazemkhani/kestrel-b/releases/tag/film-2026-12-19), made with AI video and real site screens.
- **Three files worth opening:** [`onboard/numbers.py`](onboard/numbers.py) (how prices are checked), [`server/call_token.py`](server/call_token.py) (why a caller cannot act for another seller), [`docs/proof/PHONE-LIVE-TESTS.md`](docs/proof/PHONE-LIVE-TESTS.md) (12 faults we found in our own phone agent, with simulated callers).
- **Who we met:** [the Al Dhannah souq visit](docs/proof/partners/README.md), 19 December 2026.

A seller with WhatsApp gets each order there, in Arabic. A seller with only a basic phone gets a call from Silah instead, and says yes or no. The phone part is in testing; [JUDGES.md, section 1](JUDGES.md#1-where-the-phone-service-stands-today) says exactly where it stands.

Silah connects the two. It does not sell, and it never takes or holds a payment. A seller with WhatsApp agrees delivery with the buyer herself. A seller with a basic phone never receives the buyer's number, so the Silah team would contact the buyer. We propose that young people from Al Dhafra, the Silah Runners, could carry orders for a fee the seller agrees with them.

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.

## Run it

```
uv sync                                              # Python 3.12, versions pinned in uv.lock
OFFLINE=1 uv run uvicorn server.app:app --port 8080  # then open http://localhost:8080/s/000
bash scripts/gates.sh                                # every check; last line ALL GATES PASS
```

Number `000` is never printed on a sticker. It opens the sample shop, "Umm Hamad's Dates, Liwa": an invented seller, whose page says "Sample shop" at its foot. Its order page shows the Arabic message, and its WhatsApp button holds no number: you choose who receives it, for example yourself.

## Where things are

| Folder | What it holds |
| --- | --- |
| `server/` | The web server: shop, orders, the phone agent's tools |
| `onboard/` | Voice to shop: her words to a page, with every price read by code |
| `web/shop/` | The pages, their words in each language, the brand |
| `m3/elevenlabs/` | The phone agent, as code |
| `docs/` | [Data contract](docs/CONTRACT.md), [design](docs/DESIGN.md), [deploying](docs/DEPLOY.md), [models](docs/MODELS.md), [the words we never say](docs/RULES.md), [proof](docs/proof/README.md) |
| `shipping/` | Delivery prices: built, switched off on the site, because no carrier has been asked |

## Licence and credits

MIT: see `LICENSE`. [LIBRARIES.md](LIBRARIES.md) lists every library, font, picture, AI tool and piece of reused team code, with its licence.

The code was written during the hackathon. The phone agent's shape comes from our own Track 1 entry, written in the same weeks, as LIBRARIES.md says.
