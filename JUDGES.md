# Silah: for the judges

Silah (صِلة, "the tie") gives a small seller in Al Dhafra her own online shop, made from her voice. She says what she sells and at what price, hears it read back in Arabic, and says yes. A numbered sticker on her box lets a visitor who met her at the festival order again from home.

She takes orders in one of two ways. If she has WhatsApp, the order arrives there, in Arabic. If she has only a basic phone, **Silah calls her**, reads her each order, and she answers yes or no. Silah takes no commission and never holds money: the buyer pays the seller directly.

Track 2, Community. Team Visionary. Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.

## 1. Where the phone service stands today

<!-- PHONE STATUS: change this one paragraph, and nothing else, once a full rehearsal passes on the live service. -->
> **As of 23 December 2026:** the phone tools are built and tested with simulated callers. The live service could not yet save records when we checked on 23 December, and the fix is in progress. No real seller has been called yet.

Everything else in this file follows from that line. The sample shop, the stickers and the order message do not depend on it: they are live now.

## 2. See it in two minutes

| What | Where | What you will see |
| --- | --- | --- |
| A seller's shop, from her sticker | https://silah.amirkazemkhani.com/s/000 | The sample shop "Umm Hamad's Dates, Liwa" in seven languages (Arabic, English, Hindi, Urdu, Malayalam, Russian, Chinese), with prices and the order button |
| An order | https://silah.amirkazemkhani.com/o/000?p=khalas-dates | The Arabic order message with its order code. The sample sticker shows the message instead of opening WhatsApp, so nothing is sent |
| Both phones, step by step | https://silah.amirkazemkhani.com/twin | The basic-phone route. Each step says whether it works today or is in testing |
| The film | [92 seconds, release `film-2026-12-19`](https://github.com/Kazemkhani/kestrel-b/releases/tag/film-2026-12-19) | Umm Hamad's day in the Al Dhannah souq. Made with AI video and real site screens; it shows how Silah is meant to work, not a recording of it working. The site opens with an earlier film of 75 seconds |
| The seller line (phone) | [`docs/proof/PHONE-LIVE-TESTS.md`](docs/proof/PHONE-LIVE-TESTS.md) | What we tested with simulated callers, and the 12 faults we found in our own agent |

## 3. How it works

```mermaid
flowchart LR
  setup["Silah calls her, or she sends a voice note: what do you sell?"] --> draft["Draft shop, read back to her in Arabic"]
  draft -->|"her yes"| shop["Shop page, up to 7 languages"]
  sticker["Sticker on her box"] --> shop
  shop --> choice{"How she takes orders"}
  choice -->|"She has WhatsApp"| wa["Arabic order on her own WhatsApp. Silah does not see it"]
  choice -->|"Basic phone"| form["Buyer's form: name, number, quantity"]
  form --> store["Private store, buyer details deleted after 30 days"]
  store --> call["Silah calls her and reads her the order"]
  call -->|"yes, no, or only 2"| store
  store --> status["Buyer's order page"]
  store --> runner["Runner's page (proposed role)"]
```

The two routes never mix. A WhatsApp order goes from the buyer to the seller, and Silah never receives it. Only an order sent on the form is stored, and only that one is read to a seller by phone.

Three files worth opening: [`onboard/numbers.py`](onboard/numbers.py) (why the AI cannot invent a price), [`server/call_token.py`](server/call_token.py) (why a caller cannot act for another seller), [`tests/phone/test_languages_told.py`](tests/phone/test_languages_told.py) (why she is never told her shop is in seven languages when it is not).

## 4. Technical notes

- **Stack.** Python 3.12, FastAPI, pages made on the server, no app to install. Google Cloud Run in me-central1, one instance. Voice: an ElevenLabs agent kept as code in [`m3/elevenlabs/silah-seller-line/`](m3/elevenlabs/silah-seller-line/) (prompt, five tools, tests).
- **Run it locally.**
  ```
  uv sync
  OFFLINE=1 uv run uvicorn server.app:app --port 8080   # then open http://localhost:8080/s/000
  bash scripts/gates.sh                                 # every check; last line ALL GATES PASS
  ```
- **Prices.** The language model points at her words; code reads the number from them. A price she did not say stays empty.
- **Languages.** The six translations are made by a language model, and no native speaker has checked any language yet, Arabic included. If a translation fails, her shop goes live in Arabic alone, and the agent is told to say so to her.
- **Security.** The phone tools answer only a request that carries the agent's key, and the server, never the caller, decides which seller a call is about, from a token it signed for that call. Taps, orders and new visitors are rate limited; the phone tools rely on the key and the token. Secrets live in Google Secret Manager. See [`docs/SECURITY-ORDERS.md`](docs/SECURITY-ORDERS.md).
- **Checks.** `scripts/gates.sh` runs the tests, the data contract ([`docs/CONTRACT.md`](docs/CONTRACT.md)) and the wording rules ([`docs/RULES.md`](docs/RULES.md)), which now read this file too.

## 5. What is new

- **A shop made by voice, for a seller who does not type.** She speaks and hears it read back in Arabic. No app and no form for her.
- **A sticker that goes home with the box.** A festival sale leaves the buyer a way back to the seller.
- **Orders answered by voice.** Silah calls a seller with a basic phone, and she says yes, no or "only 2".
- **Young people from Al Dhafra, as we propose it.** Silah Runners would set sellers up in person and carry orders, for a fee they agree with the seller. The Runner's page is built. Nobody works as a Runner yet.
- **No commission.** No payment passes through us.

## 6. What is real, and what is sample or simulated

| Part | Status |
| --- | --- |
| Sample shop, order message, seven languages, sticker link | **Live** at silah.amirkazemkhani.com |
| Umm Hamad's Dates (sticker 000) | **Sample.** She is invented. Her voice note is a machine voice, and the page says so |
| The seller-line agent and its five tools | **Built.** On 17 December all 18 simulated calls in the final round passed our checks, with tool answers from our server code running on a laptop. On the deployed service that day, 1 of 3 test scenarios passed, because it did not have the phone tools yet; we have not recorded a new run there |
| Phone tools on the live service | See section 1 |
| Calls to people | **None yet** |
| Tests by real users | We hold no written record of any, so we claim none here |
| Silah Runners | **Proposal**, with a working page |
| The films | **AI-generated** scenes with real site screens; the people are not real |
| Al Dhannah souq visit | **Real**, 19 December 2026: see section 7 |

The commit that is live now is on [`/version.json`](https://silah.amirkazemkhani.com/version.json).

## 7. Real people and partners

- **Sellers.** On 19 December 2026 our team lead visited the Al Dhannah Traditional Souq in Al Dhafra and showed Silah to the shops one by one. Six whose goods suit Silah said they would like to try it. Our notes, photos (people covered) and the location record are in [`docs/proof/partners/`](docs/proof/partners/). This is interest, by our own account: nobody has signed or paid anything.
- **Al Dhafra Youth Council.** The Federal Youth Authority replied to our Silah Runners proposal and introduced us to the Chairperson of the Al Dhafra Youth Council. We have written to her about a pilot. No reply is recorded yet.

## 8. Since 19 December

Written on 23 December 2026. Everything here is in this repository; it reaches the live site when this commit is deployed.

- **The phone shop tells her the truth about languages.** We found that a failed translation would have published her shop in Arabic alone while the agent let her believe it was in seven languages. Now the tools say which languages are live, and the agent says it to her. A slow translation no longer cuts the call off, and no paid translation starts unless its cost can be counted.
- **Orders hold up when several arrive together.** Limits are taken and checked in one step, so many buyers at once cannot pass them, and a hall sharing one Wi-Fi is not locked out after five buyers.
- **The server is harder to misuse.** It refuses oversized requests and reads the buyer's real address behind Google's load balancer.
- **The words match the product.** We took delivery prices off the site because no carrier had given them to us, corrected a quotation from Ma'an, labelled the sample voice as a machine voice, and removed promises Silah does not keep.
- **The souq photos protect people.** Every person we could find in the 28 pictures is covered.
- **The repository is easier to read.** Old planning folders are gone (they remain in the git history), and an automatic check reads this file, the README and `docs/proof/` for claims we may not make.

## 9. Between Milestone 3 and 19 December

- The seller line: the agent, its five tools and the signed token for each call.
- The order form, the buyer's order page and the Runner's page.
- The souq visit and the partnership proof.
- The film of Umm Hamad's day.
