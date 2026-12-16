# Phone-first Silah: a seller runs her whole shop from a basic phone

Owner of this plan: **Mustafo** (execution). Decisions and spend: **Amir**. Freeze: **19 December 2026, 23:59 UAE**.

## The vision in one paragraph

Many sellers at Al Dhafra's festivals and markets have no smartphone, no WhatsApp and no mobile data. Silah should still give them a shop. The seller never opens an app or a website. **Silah calls her** (or she calls Silah), asks what she sells and at what prices, and the AI builds her shop page online. She puts Silah QR stickers on her boxes. When a buyer orders from the shop page, **Silah calls her again**, reads out each order (product, quantity, price) in her own language, and she says yes or no by voice. Silah then tells the buyer. The AI does all the heavy lifting: building the shop, collecting orders, and briefing her. She just answers her phone.

## What already exists (do not rebuild)

| Piece                                                                         | Where                                                   | State                                                                                        |
| ----------------------------------------------------------------------------- | ------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| Voice to shop: Arabic voice note to catalogue, read back, publish on approval | `onboard/`                                              | Works (Scribe + Gemini + ElevenLabs read-back)                                               |
| Shop page in seven languages, QR stickers 001 to 060                          | `web/shop/`, `stickers/`                                | Live                                                                                         |
| Order on WhatsApp with an Arabic order code; every scan and tap is an event   | `server/`, `funnel/`                                    | Live (Syed, wp/live-taps)                                                                    |
| Morning line per seller                                                       | `morning/`, `data/morning/`                             | Works                                                                                        |
| Seller-line agent design (prompt, flow, tools, tests)                         | `m3/AGENT.md`, `m3/elevenlabs/`, `m3/tools/agentctl.py` | Designed, not deployed                                                                       |
| Twilio number + ElevenLabs phone agent                                        | Saqi repo `kestrel-a/phone/`                            | Works, tested on a real UAE call; this is team code from this hackathon, so reuse is allowed |

## What to build (in order; each ends tested and merged to `dev`)

### WP-P1. Seller onboarding by phone call (the shop is built from a call)

- An ElevenLabs phone agent "Silah seller line" (start from `m3/AGENT.md` and `m3/elevenlabs/`), Gulf Arabic first, then Urdu, Hindi, Malayalam, English.
- Flow: greet and say it is an AI and the call is recorded for the project; ask her name for the shop (or a stall name), what she sells, the price of each item, and how she wants buyers to reach her (WhatsApp, or "call me through Silah").
- A server tool `POST /api/agent/tools/create_draft_shop` that takes the call's structured result and feeds the existing `onboard/` pipeline (same catalogue schema, same approval rule).
- The agent reads the draft shop back and publishes only after she says yes. Same rule as voice to shop today.
- **Done when:** a team member with a basic phone (no data) creates a stand-in shop by one call, and it appears at `/s/NNN` in seven languages.

### WP-P2. Orders for sellers without WhatsApp

- On a shop whose seller chose "call me through Silah", the button reads "Order" (not "Order on WhatsApp"). It opens a short form: product, quantity, buyer's name, buyer's phone, with clear consent text. Nothing is sent to the seller's WhatsApp.
- `POST /api/orders` stores the order with a code, status `waiting`. Buyer phone numbers are personal data: store them outside the repository (Secret Manager or the deploy's data volume), never in logs, delete after 30 days.
- **Done when:** a stand-in order on a "call me" shop is stored with status `waiting`, and the buyer sees "Silah will confirm with the seller".

### WP-P3. The seller's daily call (her assistant)

- Outbound call once a day (time she chose) and within an hour of a new order: "You have 2 new orders. First: 3 boxes of Khalas dates, 35 dirhams each, for Ahmed. Can you do it?" She answers yes, no, or "only 2".
- Server tools: `get_seller_orders(seller)` and `set_order_status(code, accepted|declined|changed, quantity)`. The call also reads her morning line (scans and orders), as `m3/AGENT.md` designs.
- **Done when:** a test call reads two stand-in orders and her spoken answers change their status.

### WP-P4. Telling the buyer

- When she accepts, the buyer gets an SMS or WhatsApp from Silah's number: "Your order with [shop] is accepted. She will contact you about delivery." When she declines, a polite no. Until a sender is approved, show the status on the buyer's order page (`/o/<code>`), which needs no sender at all.
- **Done when:** the buyer's order page shows the seller's answer within a minute of the call ending.

## WP-P5. Silah Runners: young people of Al Dhafra run the last mile (added 16 Dec)

The Track 2 brief asks entries to "give young people from the region a role: guiding, hosting, creating, performing or running something of their own." Silah's phone-first seller needs exactly that person: someone local, with a smartphone, who can set a seller up and carry her orders to the buyer. That person is a **Silah Runner**: a young person from Liwa, Madinat Zayed or Ghayathi (16 or over; under 18 needs a parent or guardian's consent, as the hackathon rules require).

- **Set up a seller (guiding).** The runner sits with a seller who has no smartphone, starts her first Silah call on her basic phone, sticks the numbered stickers on her boxes and takes the product photos for her shop page.
- **Carry the order (running something of their own).** When the seller says yes on her call, Silah asks whether a runner should bring it. The runner's page `/r/<token>` (smartphone, seven languages, no app) lists today's pickups: which farm, what time, which order code, where to hand it over. The runner taps "Picked up" and "Handed over"; the buyer's order page `/o/<code>` shows each step.
- **Tell her story (creating).** The runner records a short voice story with the seller for her shop page, read back to the seller and published only after her yes.
- **Money.** Silah never takes or holds money. The seller and runner agree a fee per delivery between themselves; Silah only records that a runner did it, so each runner has a record of work.
- **Data rules.** Runner names and numbers live only in the private registry, never in the repository. Tests use stand-in runner R-00.
- **Done when:** a stand-in order accepted on the seller's call appears on runner R-00's page, and "Handed over" shows on the buyer's order page.
- **Proof before 19 December:** at least two young people from Al Dhafra try the runner page themselves, with written feedback in their own words saying who they are (age band and town only, no names) and their consent.

Build order for the freeze: P1, P2, P3, then P5 and P4 together (P4's buyer page shows the runner's steps).

## Rules (non-negotiable)

- All code written in this repository during the hackathon. Reusing the team's own Saqi phone code is fine; credit it in `LIBRARIES.md` or the README.
- The AI says it is an AI, and that the call is recorded, in its first sentence.
- No phone numbers, names, recordings or transcripts in the repository. Tests use stand-in sellers (`S-00`) and fixtures.
- A tap or a call is never counted as a sale. Only the seller's own "yes" changes an order to accepted.
- **Spend needs Amir's yes before it happens:** a second Twilio number, a UAE number registration, SMS/WhatsApp sender fees, and any paid model calls beyond the existing caps (`ELEVEN_CHARACTER_CAP`). Write the cost estimate in your PR.
- `bash scripts/gates.sh` ends `ALL GATES PASS` before any merge. Amir deploys `main`.

## Paste-in prompt for Mustafo (give this to your Claude Code session in the Silah repository)

```
You are working in Kazemkhani/kestrel-b (Silah, Tatweer Hackathon Edition 2, Track 2). Read CLAUDE.md, AGENTS.md, plan/PHONE-FIRST-SELLER.md, m3/AGENT.md, m3/TWILIO.md, and the Saqi phone line at https://github.com/Kazemkhani/kestrel-a/tree/main/phone first.

Goal: a seller with only a basic phone runs her whole shop through phone calls. Build WP-P1 to WP-P4 from plan/PHONE-FIRST-SELLER.md, in order, one branch each (wp/phone-p1 ... wp/phone-p4), each merged to dev only when `bash scripts/gates.sh` ends ALL GATES PASS. Write tests first for every server route and tool. Use stand-in seller S-00 and fixtures in tests; never commit a phone number, name, recording or transcript.

Before any step that costs money (a Twilio number, SMS or WhatsApp sender, extra model calls), stop and write the estimate in coordination/lane-mustafo.md, and wait for Amir's yes. Before any real call, confirm the number belongs to a consenting team member.

After each WP, append to coordination/lane-mustafo.md: what works, how you tested it (with the test output), what is left. Do not push main and do not deploy; Amir deploys. Freeze is 19 December, 23:59 UAE: if WP-P3 or P4 cannot finish, ship P1 and P2 fully working rather than four half-done pieces.
```
