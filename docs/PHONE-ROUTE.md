# The basic-phone route: the design it was built from

Written 16 December 2026 as the build plan; shortened on 23 December 2026 to what the code still follows. What works today is in [`JUDGES.md`](../JUDGES.md), section 1, not here. Code comments name these parts P1 to P5.

**Who it is for.** A seller with no smartphone, no WhatsApp and no mobile data. We have not counted how many sellers in Al Dhafra are in that position, and we know of no public figure.

**The idea.** She never opens an app or a website. Silah calls her, asks what she sells and at what prices, and makes her shop page. When a buyer orders, Silah calls her again and reads the order, and she says yes or no by voice.

## P1. Her shop, from one call

- The agent says it is an AI and that the call is recorded, asks her shop's name, what she sells, each price, and how buyers should reach her: on WhatsApp, or through Silah's call.
- `POST /api/agent/tools/create_draft_shop` feeds the same pipeline as a voice note (`onboard/`), with the same approval rule: read back to her, published only after her yes.

## P2. Orders without WhatsApp

- On a shop whose seller chose Silah's call, the button says "Order" and opens a short form: product, quantity, the buyer's name and phone, with consent text. Nothing goes to WhatsApp.
- `POST /api/orders` stores the request with status `waiting`. Buyer phone numbers are personal data: they stay outside the repository and the logs, and are deleted within 30 days.

## P3. The call that reads her orders

- Within an hour of a new request, or once a day at the time she chose: "3 boxes of Khalas dates, 35 dirhams each. Can you do it?" She answers yes, no, or "only 2". The buyer's name and number are never read out.
- `server/calls.py` works out who is due a call. A team member places each call by command, or runs `python -m server.calls watch`, which places it by itself when an order arrives. No real call has been placed either way ([how to try it, and what is missing](CALLBACK-TEST.md)).

## P4. Telling the buyer

- The buyer's order page (`/o/<code>`) shows her answer. No message is sent to the buyer.
- She never receives the buyer's number, so after her yes a Runner, or the Silah team, contacts the buyer about delivery (`python -m server.orders contact` lists the orders waiting for that). After her no, the team tells the buyer too: the same list holds declined orders. `python -m server.orders contacted <code>` takes one off the list.

## P5. Silah Runners (a proposal)

- A Runner is a young person from Al Dhafra, 16 or over, with a parent's or guardian's consent under 18, who would set sellers up in person and carry orders. Nobody works as a Runner yet.
- When the seller says yes on her call, Silah asks whether a runner should bring it. The Runner's page (`/r/<token>`) lists the pickups, and "Picked up" and "Handed over" show on the buyer's page.
- The seller and the Runner agree the fee between themselves. Silah never takes or holds money.

## Rules

- The AI says it is an AI, and that the call is recorded, in its first sentence.
- No phone numbers, names, recordings or transcripts in the repository. Tests use stand-in sellers and fixtures.
- A tap or a call is never counted as a sale. Only the seller's own yes makes an order accepted.
- A second number, a UAE number registration, message fees and paid model calls need the owner's yes first.
