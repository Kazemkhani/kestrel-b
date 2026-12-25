# Silah: for the judges

Silah (صِلة, "the tie") gives a small seller in Al Dhafra her own online shop, made from her voice. She says what she sells and at what price, hears it read back in Arabic, and says yes. A numbered sticker on her box lets a visitor who met her at the festival order again from home.

She takes orders in one of two ways. If she has WhatsApp, the order arrives there, in Arabic. If she has only a basic phone, **Silah calls her**, reads her each order, and she answers yes or no. This second way is in testing, and section 1 says exactly how far it has got. Silah takes no commission and never holds money: the buyer pays the seller directly.

Track 2, Community. Team Visionary. Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.

## 1. Where the phone service stands today

<!-- PHONE STATUS: change this one paragraph, and nothing else, once a full rehearsal passes on the live service. -->
> **As of 24 December 2026:** the live service now saves shops, orders and answers, and translates a phone shop into seven languages. That morning we rehearsed one whole order on the live site with our own test seller and an invented buyer: the shop was made and approved, the order was read out with no buyer details, the seller's answer was saved, and the runner's steps reached the buyer's page. We sent the tool requests ourselves; no phone rang. The agent in our voice account has the instructions in this repository, and only authorised calls can start it. **No real seller has been called yet.** Still open: (1) the agent has no phone number yet; (2) a team member must start each call by hand, because an order does not start one.

Everything else in this file follows from that paragraph. The sample shop and its order message do not depend on it: they are live now. No printed sticker opens a shop yet, because the numbers for sellers are not in use.

## 2. See it in two minutes

| What | Where | What you will see |
| --- | --- | --- |
| A seller's shop (the sample) | https://silah.amirkazemkhani.com/s/000 | The sample shop "Umm Hamad's Dates, Liwa" in seven languages (Arabic, English, Hindi, Urdu, Malayalam, Russian, Chinese), with prices and the order button |
| An order | https://silah.amirkazemkhani.com/o/000?i=khalas-dates:2,date-syrup:1 | Two products in one order: the list, the total, and the Arabic message with its order code. "Open WhatsApp" opens WhatsApp with the message and no number, so you can send it to yourself. "Silah calls her" shows the other way, for a seller with no WhatsApp: the call, step by step. Nothing goes to a seller, because the sample seller is invented |
| Both phones, step by step | https://silah.amirkazemkhani.com/twin | The basic-phone route. Each step says whether it works today or is in testing |
| The film | [92 seconds, release `film-2026-12-19`](https://github.com/Kazemkhani/kestrel-b/releases/tag/film-2026-12-19) | Umm Hamad's day in the Al Dhannah souq. Made with AI video and real site screens; it shows how Silah is meant to work, not a recording of it working. In one scene an order goes to her WhatsApp and Silah also calls her: the product keeps those two routes apart |
| The seller line (phone) | [`docs/proof/PHONE-LIVE-TESTS.md`](docs/proof/PHONE-LIVE-TESTS.md) | What we tested with simulated callers, and the 12 faults we found in our own agent |

## 3. How it works

```mermaid
flowchart LR
  setup["Silah calls her, or a team member records her voice note: what do you sell?"] --> draft["Draft shop, read back to her in Arabic"]
  draft -->|"her yes"| shop["Shop page, up to 7 languages"]
  sticker["Sticker on her box"] --> shop
  shop --> choice{"How she takes orders"}
  choice -->|"She has WhatsApp"| wa["Arabic order on her own WhatsApp, sent by the buyer"]
  choice -->|"Basic phone"| form["Buyer's form: name, number, quantity"]
  form --> store["Private store, buyer details kept at most 30 days"]
  store --> call["Silah calls her and reads her the order"]
  call -->|"yes, no, or only 2"| store
  store --> status["Buyer's order page"]
  store --> runner["Runner (proposed role) or the Silah team contacts the buyer"]
```

The two routes never mix. On the WhatsApp route, Silah writes the message and keeps the order code, the product and the time of the tap. It does not see whether the message was sent, or who sent it. On the basic-phone route, the order sent on the form is stored and read to the seller by phone. She is never given the buyer's number, so after her yes a Runner or the Silah team contacts the buyer about delivery.

Three files worth opening: [`onboard/numbers.py`](onboard/numbers.py) (how prices are checked), [`server/call_token.py`](server/call_token.py) (why a caller cannot act for another seller), [`tests/phone/test_languages_told.py`](tests/phone/test_languages_told.py) (how we stop her being told her shop is in seven languages when it is not).

## 4. Technical notes

- **Stack.** Python 3.12, FastAPI, pages made on the server, no app to install. Google Cloud Run in me-central1, one instance. Voice: an ElevenLabs agent kept as code in [`m3/elevenlabs/silah-seller-line/`](m3/elevenlabs/silah-seller-line/) (prompt, six tools, tests).
- **Run it locally.**
  ```
  uv sync
  OFFLINE=1 uv run uvicorn server.app:app --port 8080   # then open http://localhost:8080/s/000
  bash scripts/gates.sh                                 # every check; last line ALL GATES PASS
  ```
- **Prices.** From a voice note, a separate speech service writes the transcript, the language model points at her words, and code reads each price from them. A price she did not say stays empty. On a call the check is weaker: the agent itself writes down her words, and code reads the price from what it wrote. So she hears every price and says yes before anything is published.
- **Orders.** An order is saved only after Silah has read the item, the amount and the price to her and she has given a clear yes. The server checks this itself, in the words of the call ([`server/heard.py`](server/heard.py)). "Maybe", "yes, but" and silence save nothing. It reads words, not meaning, and it relies on what the voice service heard.
- **Languages.** The six translations are made by a language model, and no native speaker has checked any language yet, Arabic included. If a translation fails, her shop goes live in Arabic alone, and the agent is instructed to say so to her (not yet tried with the agent, see section 1).
- **Security.** The phone tools answer only a request that carries the agent's key, and the server, never the caller, decides which seller a call is about, from a token it signed for that call. Taps, orders and new visitors are rate limited; the phone tools rely on the key and the token. Secrets live in Google Secret Manager. See [`docs/SECURITY-ORDERS.md`](docs/SECURITY-ORDERS.md).
- **Buyers' details.** The name and number from the order form are deleted from day 22, and our storage keeps a deleted file seven more days, so nothing should be left after 30. The deletion runs when somebody opens a shop or order page. A storage rule that needs no visitor is not switched on yet, and we will not open the form to real buyers before it is.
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
| Sample shop, its order message and its seven languages, at `/s/000` | **Live** at silah.amirkazemkhani.com |
| Printed stickers for sellers | **Not in use yet.** Their numbers open a page that says so |
| Umm Hamad's Dates (sticker 000) | **Sample.** She is invented. Her voice note is a machine voice, and the page says so |
| The seller-line agent and its tools | **Built.** On 17 December 16 of 18 simulated calls passed our checks, with tool answers from our server code running on a laptop. The other two, both of one simulated caller, were inconclusive; we changed one instruction and both then passed. The instructions changed again on 23 December; on 24 December all nine simulated callers passed on them, one call each, again with tool answers from a laptop. On the deployed service on 17 December, 1 of 3 test scenarios passed, because it did not have the phone tools yet; the agent has not been run against it again. A sixth tool, `stop_calls`, which keeps a request not to be called again, was added to this repository on 24 December; it is not yet in the agent in our voice account, and no simulated caller has tried it |
| Phone tools on the live service | See section 1 |
| Calls to people | **None yet** |
| Tests by real users | We hold no written record of any, so we claim none here |
| Silah Runners | **Proposal**, with a working page |
| The film | **AI-generated** scenes with real site screens; the people are not real |
| Al Dhannah souq visit | **Real**, 19 December 2026: see section 7 |

The commit that is live now is on [`/version.json`](https://silah.amirkazemkhani.com/version.json).

## 7. Real people and partners

- **Sellers.** On 19 December 2026 our team lead visited the Al Dhannah Traditional Souq in Al Dhafra and showed Silah to the shops one by one. Six whose goods suit Silah said they would like to try it. Our notes, photos (people covered) and the location record are in [`docs/proof/partners/`](docs/proof/partners/). This is interest, by our own account: nobody has signed or paid anything.
- **Al Dhafra Youth Council.** The Federal Youth Authority replied to our Silah Runners proposal and introduced us to the Chairperson of the Al Dhafra Youth Council. We have written to her about a pilot. No reply is recorded yet.

## 8. Since 19 December

Written on 23 December 2026, with one entry added on 24 December. Everything here is in this repository.

- **24 December: live.** The new site and server went live at 09:28. The live service was then allowed to save and delete its own records and to translate. The whole order in section 1 was rehearsed there and its test records were deleted afterwards. The phone agent was updated and locked: only authorised calls can start it, and recordings are deleted after 30 days. Buyers' details and unfinished shops are also deleted by the storage service itself after 22 days.

- **23 December: new pages, and a screen that shows a call.** The home, shop and order pages are redesigned. On the sample shop a buyer can now put several products in one WhatsApp order, hear the sample voice in place, and change language without losing the list. The basic-phone order page stays dark until the seller says yes. A new page, `/stage`, plays one call from ring to open shop: it is a rehearsal with the sample seller and a machine voice, and says so on screen the whole time. The same page can show a real call to a seller who agrees to it. We have tried that only with our own server code and a made-up seller, never with a phone call.
- **23 December: safer when things go wrong.** A double tap on Send makes one order. Two servers running at once cannot overwrite each other's answers. A stranger cannot choose a buyer's order code and follow her order. A seller's own words from the call never appear on her public page: only what she heard read back and approved. All of this is tested on our own machines, with a stand-in for the storage service. The live rehearsal of 24 December did not repeat these faults on purpose.
- **23 December: faults we found by attacking our own new pages.** The screen for a real call could have shown a phone number said in words, or things a seller said about her family. It now receives only each product's name, unit and price. A price that changed while a buyer was ordering went through unseen; now the buyer is shown the new price first. Going back and sending again made two orders; now it makes one. Tested in our own browsers.
- **She is to be told which languages her shop really has.** We found that a failed translation would have published her shop in Arabic alone while the agent let her believe it was in seven languages. The tools now say which languages are complete, and the agent's instructions tell it to repeat that. The agent has had this instruction since 24 December. A slow translation no longer cuts the call off, and no paid translation starts unless its cost can be counted.
- **Orders hold up when several arrive together.** Limits are taken and checked in one step, so many buyers at once cannot pass them, and a hall sharing one Wi-Fi is not locked out after five buyers.
- **The server is harder to misuse.** It refuses oversized requests and reads the buyer's real address behind Google's load balancer.
- **The words are closer to the product.** We took delivery prices off the site because no carrier had given them to us, and with them the earlier film, which showed those prices and promised things Silah does not do. We corrected a quotation from Ma'an and labelled the sample voice as a machine voice.
- **Buyers know who will contact them.** The order page used to say the seller would. She never receives the buyer's number, so it now says the Silah team will.
- **She hears her shop's name too.** The read-back left it out, so a misheard name could have gone online unheard.
- **The souq photos protect people.** Every person we could find in the 28 pictures is covered.
- **The repository is easier to read.** Old planning folders are gone (they remain in the git history), and an automatic check reads this file, the README and `docs/proof/` for claims we may not make.

## 9. Between Milestone 3 and 19 December

- The seller line: the agent, its five tools and the signed token for each call.
- The order form, the buyer's order page and the Runner's page.
- The souq visit and the partnership proof.
- The film of Umm Hamad's day.
