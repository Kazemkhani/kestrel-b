# Silah: for the judges

Silah (صِلة, "the tie") gives a small seller in Al Dhafra who has only a basic phone her own online shop, by voice. She tells Silah on a phone call what she sells and at what price, and her shop page appears in seven languages. A numbered sticker on her box lets a visitor who met her at the festival order again from home, on her own WhatsApp. Silah calls her with each order and she answers yes or no. Young people from Al Dhafra, the Silah Runners, set sellers up and carry orders. Silah takes no commission and never holds money: the buyer pays the seller directly.

Track 2, Community. Team Visionary. Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.

## 1. See it working in two minutes

| What                              | Where                                                              | What you will see                                                                                                                                                |
| --------------------------------- | ------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A seller's shop, from her sticker | https://silah.amirkazemkhani.com/s/000                             | The sample shop "Umm Hamad's Dates, Liwa" in seven languages (Arabic, English, Hindi, Urdu, Malayalam, Russian, Chinese), with prices and the order button       |
| An order                          | https://silah.amirkazemkhani.com/o/000?p=khalas-dates              | The Arabic order message with its order code, ready for the seller's WhatsApp. Sticker 000 is never printed: it shows the order text instead of opening WhatsApp |
| The film                          | [92 s, release `film-2026-12-19`](https://github.com/Kazemkhani/kestrel-b/releases/tag/film-2026-12-19) | Umm Hamad's day in the Al Dhannah souq: her shop by phone, a festival order, a Runner delivering. Made with AI video and the real site screens                   |
| The seller line (phone)           | [`docs/proof/PHONE-LIVE-TESTS.md`](docs/proof/PHONE-LIVE-TESTS.md) | The ElevenLabs agent, its five tools and 18 of 18 simulated calls passing every check                                                                            |

## 2. How it works

```mermaid
flowchart LR
  subgraph Seller["Seller (basic phone, Gulf Arabic)"]
    call1["Phone call: 'Khalas dates, 35 a box'"]
    call2["Phone call: 'New order, 2 boxes. Accept?' -> 'Yes'"]
  end
  subgraph Agent["ElevenLabs voice agent: Silah seller line"]
    tools["Webhook tools: create_draft_shop, publish_shop,<br/>get_seller_orders, set_order_status, get_seller_morning_line"]
  end
  subgraph Server["Silah server (FastAPI on Google Cloud Run, me-central1)"]
    api["/api/agent/tools/*<br/>checks X-Silah-Agent-Key and a signed per-call token"]
    shop["/s/&lt;n&gt; shop page, 7 languages"]
    order["/o/&lt;n&gt; order text with order code"]
    store["Shop and order records"]
  end
  subgraph Buyer["Visitor, at the festival or at home"]
    sticker["Scans the numbered sticker on her box"]
    wa["Sends the order on the seller's WhatsApp"]
  end
  runner["Silah Runner (young person from Al Dhafra):<br/>sets sellers up, carries orders"]
  call1 --> Agent --> api --> store --> shop
  sticker --> shop --> order --> wa
  wa --> store
  store --> api --> Agent --> call2
  call2 --> runner
```

Money never passes through Silah: the buyer pays the seller directly, in cash or by bank transfer.

## 3. Technical notes

- **Stack.** Python 3.12, FastAPI, server-rendered pages, no app to install. Deployed on Google Cloud Run in me-central1, one instance. Voice: an ElevenLabs conversational agent defined as code in [`m3/elevenlabs/silah-seller-line/`](m3/elevenlabs/silah-seller-line/) (prompt, tools, tests).
- **Run it locally.**
  ```
  uv sync
  OFFLINE=1 uv run uvicorn server.app:app --port 8080   # then open http://localhost:8080/s/000
  bash scripts/gates.sh                                 # every check; last line ALL GATES PASS
  ```
- **The agent.** `python3 m3/tools/agentctl.py create` builds the agent from the spec; `agentctl.py test` runs its simulated calls.
- **Security.** The phone tools only answer requests carrying the agent key (`X-Silah-Agent-Key`), and the server, never the caller, decides which seller a call is about: each call carries a short-lived token signed by the server ([`server/call_token.py`](server/call_token.py)). Requests are rate-limited. Secrets live in Google Secret Manager, never in the repository. See [`docs/SECURITY-ORDERS.md`](docs/SECURITY-ORDERS.md).
- **Checks.** `scripts/gates.sh` runs the tests, the wording rules ([`docs/RULES.md`](docs/RULES.md)) and the data contract ([`docs/CONTRACT.md`](docs/CONTRACT.md)).

## 4. What is new

- **A shop made by a phone call, for a seller who does not type.** No app, no form: she speaks, Silah reads her shop back to her, and it goes live in seven languages for the visitors she actually meets (Arabic, South Asian and Chinese-speaking buyers).
- **A sticker that outlives the festival.** The numbered sticker turns a one-off festival sale into repeat orders from anywhere in the UAE, straight to her own WhatsApp.
- **Orders confirmed by voice.** Silah calls her with each order and she answers yes, no or "only 2", which suits a seller who will not open an app.
- **Young locals as the human layer.** The Silah Runners set sellers up in person and deliver, which gives young people in Al Dhafra paid, local work.
- **No middleman cut.** No commission, no payment through us.

## 5. What is real, and what is sample or simulated

| Part                                                 | Status                                                                                                                            |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Shop page, order text, seven languages, sticker flow | **Live** at silah.amirkazemkhani.com                                                                                              |
| Umm Hamad's Dates (sticker 000)                      | **Sample** seller, invented for the demo and labelled as such                                                                     |
| ElevenLabs seller-line agent and its five tools      | **Real agent**; tested with **simulated** callers (18 of 18 passed). No real seller has been called yet                           |
| Phone tools on the deployed server | **Live** since 19 December 2026 (build `ebbdb09`, see [`/version.json`](https://silah.amirkazemkhani.com/version.json)); they answer only with the agent key and a signed call token |
| The film                                             | **AI-generated** scenes (Google Veo and Gemini) with the real site screens and an ElevenLabs voice; the people in it are not real |
| Al Dhannah souq visit                                | **Real**: 19 December 2026, see the partnership proof                                                                             |

## 6. Real people and partners

- **Sellers.** On 19 December 2026 our team lead visited the Al Dhannah Traditional Souq in Al Dhafra and showed Silah to the shops one by one. Their confirmations, photos (faces blurred) and the location record are in [`docs/proof/partners/`](docs/proof/partners/).
- **Al Dhafra Youth Council.** The Federal Youth Authority replied to our Silah Runners proposal and introduced us to the Chairperson of the Al Dhafra Youth Council; we have written to her about a pilot. Details in the same folder.

## 7. Changes since Milestone 3

- The seller line: an ElevenLabs agent that builds a shop from one call and reads a seller her orders, with five webhook tools and signed per-call tokens.
- The souq visit and the partnership proof.
- The film of Umm Hamad's day.
- The deploy script mounts the phone line's two keys from Secret Manager and stays closed if they are missing.
