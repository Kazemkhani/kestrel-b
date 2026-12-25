# Words and claims: one word per idea, and the sentences we never say

Written 9 December 2026, corrected 23 December 2026. Every screen, every pitch line, every README and every answer to a judge obeys this file. Gate G8 (`scripts/claims.py`) reads the last section and checks `web/`, the page words in `server/`, `docs/proof/`, `JUDGES.md`, `README.md` and `LIBRARIES.md`.

## 1. Writing rules

- British English (colour, metre, organise, licence as a noun, programme). No em-dashes, no en-dashes, no emojis.
- Short sentences. Results first, then how. Say why a thing matters before what it is.
- **No orphan numbers.** Every number carries its setup: what was counted or measured, where, when, by whom, and what it means. "3" alone is noise; "3 of the 5 stickers on boxes were scanned again after the visitor left the market" is a result.
- A simulated number is introduced as "we estimate" or "estimate:", with its one-sentence assumption.
- Name what already exists before saying what we add. Say "we found none", never "there is none".
- Plain words on any screen a visitor sees first. Arabic beside English on any screen a resident reads.

## 2. Glossary: one word for one idea

| Word                            | Arabic                        | Means                                                                                                             | Never say instead                                                |
| ------------------------------- | ----------------------------- | ----------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| Silah                           | صِلة                           | The Track 2 product: the sticker, the one-page shop, the order on WhatsApp or by Silah's call                     | "marketplace", "e-commerce platform", "the app"                  |
| morning line                    | رسالة الصباح                  | A short text about her stickers, for one seller. Written for the sample seller only: nothing sends it | "alert", "notification", "AI recommendation"                     |
| sticker                         | ملصق                          | The numbered QR sticker on a stall or a box                                                                       | "tag", "NFC", "code" alone                                       |
| scan                            | مسح                           | A visitor opening the shop page from a sticker                                                                    | "visit", "user", "customer"                                      |
| tap                             | ضغطة                          | A visitor pressing "Order on WhatsApp" or "Order"                                                                            | "order", "sale", "conversion"                                    |
| enquiry                         | استفسار                       | A message with a Silah code that the seller confirms reached her                                                  | "lead", "order"                                                  |
| order                           | طلب                           | A sale the seller confirms                                                                                        | "transaction", "revenue"                                         |
| after-24h enquiry               | استفسار بعد ٢٤ ساعة           | A confirmed enquiry more than 24 hours after that visitor's first scan                                            | "repeat customer", "loyal customer"                              |
| funnel                          | مراحل الطلب                   | The counts from sticker placed to order confirmed                                                                 | "conversion rate" without its counts                             |
| seller page                     | صفحة البائع                   | The seller's private page with her morning line and order buttons                                                 | "dashboard", "portal", "account"                                 |
| stand-in                        | بيانات تجريبية                | Invented data in the real shape, always labelled                                                                  | "demo data" without a label, "sample results"                    |
| measured                        | مُقاس                          | A person, an instrument or a satellite measured it                                                                | "real", "actual", "verified"                                     |
| estimate                        | تقدير                         | The team calculated it (contract kind `simulated`)                                                                | "forecast" for anything but the weather, "prediction", "AI says" |

## 3. Never say, and what to say instead

| Tempting sentence                                                                               | True sentence                                                                                                                                                                               | Why                                                                                                                                                                     |
| ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| "Built with / endorsed by / in partnership with EAD, ADAFSA, DCT, the festival or the sponsor." | "Not a service of any government body, the festival or the sponsor."                                                                                 | No such relationship exists                                                                                                                                             |
| "Silah is a marketplace for Liwa dates."                                                        | "Silah connects a visitor to the seller's own WhatsApp."                                                                                                                                    | It must never present as a food marketplace                                                                                                                             |
| "120 people ordered." (from taps)                                                               | "120 people pressed Order; the sellers confirm 31 messages reached them." (illustrative)                                                                                                    | A tap is not an enquiry                                                                                                                                                 |
| "She calls Silah." | "Silah calls her." | No number exists for her to call, and a call Silah did not place cannot know who she is |
| "The phone line is live." | The one paragraph in `JUDGES.md` section 1, word for word. | It changes only after a full rehearsal passes on the live service |
| "Her shop is in seven languages." (about a shop made by phone) | What the tool answered for that shop. | A translation can fail, and then her shop is in Arabic only |
| "The AI cannot invent a price." | "She hears every price and says yes before it is published." | On a call the agent writes down her words itself, so it could write a wrong price |
| "The stickers are live." | "The sample shop is live." | No printed number opens a shop yet |
| "The seller will contact the buyer." (basic phone) | "The Silah team will contact you about delivery." | She never receives the buyer's number |
| "18 of 18 simulated calls passed." | "16 of 18 passed on 17 December; the other two passed after one change." | Only one persona was run again |
| "Repeat customers."                                                                             | "Enquiries more than 24 hours after the visitor's first scan."                                                                                                                              | We cannot see repeat purchase, only timing                                                                                                                              |
| "Customers from Dubai."                                                                         | "Visitors who tapped Dubai."                                                                                                                                                                | Location is known only when tapped or reported                                                                                                                          |
| "Al Dhafra's 325,735 residents benefit."                                                        | Never use the population as a beneficiary count.                                                                                                                                            | Most residents are working expatriates on industrial sites (`sources/track2-FACTS.md` section 5)                                                                       |
| "The first", "the only", "nobody else does this".                                               | "We found none."                                                                                                                                                                            | We cannot prove a negative                                                                                                                                              |
| "Official partner of the Liwa festival."                                                        | Never.                                                                                                                                                                                      | Untrue                                                                                                                                                                  |
| "Tested with farm workers in Liwa" when a tester was a stand-in in Dubai or was reached remotely. | "Tested with a farm worker on a date farm near Dubai (a stand-in)", or "by phone". | Every record states its route (`07-EVIDENCE-PLAN.md` section 2.1) |
| Anything about what other teams are building, or that we are ahead of them. | Say nothing about other teams. | We have no information on other teams |
| Anything that names a worker's or seller's nationality.                                         | Language only, and only if they told us.                                                                                                                                                    | Privacy and dignity                                                                                                                                                     |

## 4. Labels that must appear on screen

**Changed 16 December 2026 (Amir, owner):** the band, the notes panel and the machine-translation and provenance notes are removed from every visitor page; each page carries one small footer line instead ("Sample shop, made for the Tatweer Hackathon." on the sample shop and its order page, "Made for the Tatweer Hackathon." elsewhere). The table below stays the rule for pitch documents, the console and any recorded result.

| Situation                            | Words                                                                                                                        |
| ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Bundle is a fixture                  | STAND-IN DATA, NOT A RESULT                                                                                                  |
| A simulated number                   | "estimate:" and its one-sentence assumption                                                                                  |
| A measured number                    | "measured on <date> by <role>"                                                                                               |
| Machine-translated text              | "Machine translated, not yet checked by a native speaker"                                                                    |
| A recording instead of a live result | "Recorded on <date>. Not live."                                                                                              |
| Every product page footer            | "Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor." |

**Never** use the logo or colours of EAD, ADAFSA, DCT Abu Dhabi, the Liwa International Festival, the Abu Dhabi Heritage Authority, Ma Hawa or the Tatweer Hackathon on a product screen. Never draw or generate a picture of a real person, an official or a ruler.

## 5. Machine-readable claims check (scripts/claims.py reads these blocks)

Format: `regex ||| reason`. Case-insensitive. A match in the first block fails the gate. A match in the second block is listed for a person to read.

```forbidden
\b(AI|it) (cannot|can't|never) (invents?|makes? up) a price ||| on a call the agent writes down her words; say she hears every price and says yes
\b18 of (the )?18\b ||| 16 of 18 passed; one persona was run again after a change
\bshe will (contact|call|phone) (you|him|the buyer) ||| on the basic-phone route she never receives the buyer's number
\bstickers?\b[^.\n]{0,40}\b(is|are) (now )?live\b ||| no printed number opens a shop yet
\bafter (30|thirty) days\b[^.\n]{0,20}\bdeleted?\b|\bdeletes? them after 30 days\b ||| within 30 days: docs/CONTRACT.md section 8
لا يخترع سعر ||| on a call the agent writes down her words
ستتواصل معك بخصوص ||| on the basic-phone route she never receives the buyer's number
\bshe (calls|phones|rings) silah\b ||| Silah calls her; no number exists for her to call
\b(each|every) morning\b[^.\n]{0,40}\b(message|line|call) ||| nothing is sent each morning
\bone word on whatsapp\b ||| Silah reads no WhatsApp message
\bcustomer list\b ||| Silah keeps no customer list
\bcounts? every (scan|order)\b ||| Silah counts scans and taps; a tap is not an order
\bapproves? every word\b ||| she hears the Arabic only, never the six translations
\bnowhere else\b ||| the calls, the machine voices, the pictures and the film are AI too
branding, digital marketing, AI tools ||| not Ma'an's words; quote the linked page
\b(Aramex|DHL|FedEx)\b ||| no carrier has given us a price
\bphone (tools?|line|agent|service)\b[^.\n]{0,30}\b(is|are|went) (now )?live\b ||| change JUDGES.md section 1 only after a full rehearsal on the live service
\b(tested|used) (with|by) (\w+ )?(real )?(workers|sellers|buyers|visitors)\b ||| no record of a real tester exists
\btheir (signed )?confirmations?\b ||| the sellers signed and wrote nothing
\bsellers? (signed|joined|use|uses) silah\b ||| no seller uses Silah yet
قائمة زبائن ||| Silah keeps no customer list
بكلمة واحدة على واتساب ||| Silah reads no WhatsApp message
كل صباح تصلك ||| nothing is sent each morning
salinity map ||| not a Silah claim
(soil )?salinity (from|by|via) (space|satellite) ||| cannot be validated
\b(endorsed|approved|certified) by ||| no endorsement exists
\bin partnership with ||| no partnership exists
\b(official )?partner(ed|s)? (of|with) (the )?(EAD|ADAFSA|DCT|Ma Hawa|Liwa|Heritage Authority|Tatweer) ||| no partnership exists
\bguarantee[sd]? ||| no guarantees
\bsaves? (money|AED|dirhams?|Dh) ||| no cost source
\bproven to\b ||| say what was measured
\b325,?735\b ||| population is not the beneficiary count
\b(Pakistani|Bangladeshi|Indian|Keralite|Malayali) (workers?|sellers?|farmers?) ||| language only, never nationality
```

```review
\bmarketplace\b ||| allowed only in "not a marketplace"
\breal[- ]time\b ||| say how often it updates
\brepeat (customer|purchase|buyer)s? ||| say after-24h enquiries
\b(first|only|unique|nobody else|no one else)\b ||| unsupported comparison; say "we found none"
\b(predict|prediction|predicts)\b ||| say flag, label or estimate
\b(color|analyze|organize|optimize|utilize|center|program)\b ||| British spelling
\b(leverage\w*|seamless\w*|robust|cutting-edge|revolution\w+|game-chang\w+|unlock\w*|empower\w*|delve\w*|holistic|synerg\w+)\b ||| filler; write plainly
\bcurrently\b ||| say when
\b147,?900\b ||| tagged [SEARCH]; re-open the WAM release before use
```
