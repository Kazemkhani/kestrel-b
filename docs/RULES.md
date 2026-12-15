# 14 Words and claims: one word per idea, and the sentences we never say

Written Wednesday 9 December 2026. Every screen, every pitch line, every README, every judge answer and every Check-in text obeys this file. Lane 1 copies it into each repository as `docs/RULES.md` in WP-01 and WP-02, and WP-03 turns the last section into a gate.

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
| Saqi                            | ساقي                          | The Track 1 product: the morning line and the farm card                                                           | "the app", "the platform", "AI irrigation system"                |
| Silah                           | صِلة                           | The Track 2 product: the sticker, the one-page shop, the WhatsApp order, the seller's morning line                | "marketplace", "e-commerce platform", "the app"                  |
| morning line                    | رسالة الصباح                  | The one daily message to one named person. Saqi's goes to the farm worker; Silah's is "the seller's morning line" | "alert", "notification", "AI recommendation"                     |
| farm card                       | بطاقة المزرعة                 | The one page for the farm owner                                                                                   | "report", "dashboard", "analysis"                                |
| twin                            | الخريطة عبر الزمن             | The map of the Liwa crescent replayed over forty years, flat first, 3D later. The stage, not the product          | "digital twin of Al Dhafra", "metaverse", "simulation"           |
| plot                            | قطعة                          | One field of palms drawn on the map                                                                               | "farm", unless the owner told us it is his farm                  |
| palm vigour                     | نشاط النخيل                   | How green the palm cover is, from Landsat (NDVI)                                                                  | "salinity", "soil health", "palm health"                         |
| steady, slipping, failing, bare | ثابتة، تتراجع، متدهورة، جرداء | Labels for palm vigour on a plot, defined in `docs/METHOD.md`                                                     | "dying", "abandoned", "salty", "bad farm"                        |
| well reading                    | قراءة البئر                   | The conductivity of the well water, measured with a calibrated pen                                                | "salinity map", "soil salinity"                                  |
| flush                           | غسل الأملاح                   | Extra water that carries salt below the roots (FAO Paper 29 calls it leaching)                                    | "leaching" on screens, "detox", "cleanse"                        |
| crop need                       | حاجة النخيل للماء             | Water the palms use today, from the weather and the crop factor                                                   | "optimal irrigation", "smart irrigation"                         |
| bucket test                     | اختبار الدلو                  | Measuring a farm's own emitter flow with a bucket, a jug and a stopwatch                                          | "audit", "sensor", "smart metering"                              |
| sticker                         | ملصق                          | The numbered QR sticker on a stall or a box                                                                       | "tag", "NFC", "code" alone                                       |
| scan                            | مسح                           | A visitor opening the shop page from a sticker                                                                    | "visit", "user", "customer"                                      |
| tap                             | ضغطة                          | A visitor pressing "Order on WhatsApp"                                                                            | "order", "sale", "conversion"                                    |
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
| "Saqi maps soil salinity from space."                                                           | "Saqi shows palm vigour from satellite, and your well reading from a pen."                                                                                                                  | A satellite salinity map cannot be validated without ground samples; sand and sabkha imitate salt; nothing is seen under a canopy (`sources/track1-DATA.md` section 2) |
| "Water from air can save Liwa's farms."                                                         | "The sponsor's technology makes drinking water. Farms need water on a different scale."                                                                                                     | The sponsor's KEZAD plant makes 12,000 litres a day of drinking water [V]; the emirate's farms pump about 1,756 million cubic metres a year [V]                         |
| "We know why your palms declined."                                                              | "Your palms' vigour started falling in [year]. You know why."                                                                                                                               | Decline can be salt, a stopped pump, removed palms, red palm weevil or a decision                                                                                       |
| "Built with / endorsed by / in partnership with EAD, ADAFSA, DCT, the festival or the sponsor." | "Built on public data and FAO guidance. Not a service of any government body, the festival or the sponsor."                                                                                 | No such relationship exists                                                                                                                                             |
| "Saqi saves 50% of water."                                                                      | "On farm F-01, over five days, following the line used [n] litres less per palm than the usual schedule: an estimate from its measured emitter flow and the run times the worker reported." | Only a measured farm and a stated period support a saving                                                                                                               |
| "Saqi saves farmers money."                                                                     | Say nothing about money.                                                                                                                                                                    | Water is subsidised and we have no cost source                                                                                                                          |
| "The AI tells the worker what to do."                                                           | "Saqi advises. The owner decides."                                                                                                                                                          | The owner decides; the line says so                                                                                                                                     |
| "8,000 Liwa farms were abandoned."                                                              | "Around 8,000 farms across the emirate were abandoned due to high salinity, according to EAD."                                                                                              | The figure is emirate-wide, not Liwa (`sources/track1-FACTS.md` B1)                                                                                                    |
| "Liwa's groundwater fell 14 metres."                                                            | Only after re-opening the source.                                                                                                                                                           | Tagged [S]                                                                                                                                                              |
| "Silah is a marketplace for Liwa dates."                                                        | "Silah connects a visitor to the seller's own WhatsApp."                                                                                                                                    | It must never present as a food marketplace                                                                                                                             |
| "120 people ordered." (from taps)                                                               | "120 people pressed Order; the sellers confirm 31 messages reached them." (illustrative)                                                                                                    | A tap is not an enquiry                                                                                                                                                 |
| "Repeat customers."                                                                             | "Enquiries more than 24 hours after the visitor's first scan."                                                                                                                              | We cannot see repeat purchase, only timing                                                                                                                              |
| "Customers from Dubai."                                                                         | "Visitors who tapped Dubai."                                                                                                                                                                | Location is known only when tapped or reported                                                                                                                          |
| "Al Dhafra's 325,735 residents benefit."                                                        | Never use the population as a beneficiary count.                                                                                                                                            | Most residents are working expatriates on industrial sites (`sources/track2-FACTS.md` section 5)                                                                       |
| "The first", "the only", "nobody else does this".                                               | "We found none."                                                                                                                                                                            | We cannot prove a negative                                                                                                                                              |
| "The government has no tool for this."                                                          | "EAD and ADAFSA hold the data and a web calculator. Saqi carries the advice to the person at the valve."                                                                                    | They do have tools (`sources/track1-FACTS.md` C)                                                                                                                       |
| "Real-time satellite monitoring."                                                               | "Yearly satellite images since the 1980s."                                                                                                                                                  | Annual composites                                                                                                                                                       |
| "Farm workers here speak Urdu, Bengali and Malayalam."                                          | "We start with Urdu, Bengali, Malayalam and Arabic, and ask each worker."                                                                                                                   | The language mix is UNVERIFIED                                                                                                                                          |
| "Proven to reduce salinity."                                                                    | "We measured the gap between water applied and water needed."                                                                                                                               | Ten days cannot show salt falling                                                                                                                                       |
| "Early warning years ahead."                                                                    | Only the backtest's measured lead, with its misses and false alarms.                                                                                                                        | Pre-registered result decides the wording                                                                                                                               |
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
| Satellite vigour                     | "Palm vigour from Landsat (satellite), not a salt measurement"                                                               |
| Machine-translated text              | "Machine translated, not yet checked by a native speaker"                                                                    |
| A recording instead of a live result | "Recorded on <date>. Not live."                                                                                              |
| Every product page footer            | "Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor." |
| Map views                            | The credit lines from `data/meta.json`                                                                                       |

**Never** use the logo or colours of EAD, ADAFSA, DCT Abu Dhabi, the Liwa International Festival, the Abu Dhabi Heritage Authority, Ma Hawa or the Tatweer Hackathon on a product screen. Never draw or generate a picture of a real person, an official or a ruler.

## 5. Machine-readable claims check (WP-03 reads these blocks)

Format: `regex ||| reason`. Case-insensitive. A match in the first block fails the gate. A match in the second block is listed for a person to read.

```forbidden
salinity map ||| say palm vigour and well reading
(soil )?salinity (from|by|via) (space|satellite) ||| cannot be validated
water[- ]from[- ]air[^.\n]{0,60}\b(farm|irrigat|palm|crop) ||| drinking water only; wrong scale
\bwe know why ||| the owner knows the cause
\b(endorsed|approved|certified) by ||| no endorsement exists
\bin partnership with ||| no partnership exists
\b(official )?partner(ed|s)? (of|with) (the )?(EAD|ADAFSA|DCT|Ma Hawa|Liwa|Heritage Authority|Tatweer) ||| no partnership exists
\bguarantee[sd]? ||| no guarantees
\bsaves? (money|AED|dirhams?|Dh) ||| no cost source
\bproven to\b ||| say what was measured
\b(Liwa|Liwa's) (8,?000|eight thousand) farms ||| the figure is emirate-wide
\b325,?735\b ||| population is not the beneficiary count
\b(Pakistani|Bangladeshi|Indian|Keralite|Malayali) (workers?|sellers?|farmers?) ||| language only, never nationality
```

```review
\bmarketplace\b ||| allowed only in "not a marketplace"
\breal[- ]time\b ||| satellite data here is yearly
\brepeat (customer|purchase|buyer)s? ||| say after-24h enquiries
\b(first|only|unique|nobody else|no one else)\b ||| unsupported comparison; say "we found none"
\b(predict|prediction|predicts)\b ||| say flag, label or estimate
\b(abandon\w*)\b ||| use only with the EAD source and "emirate-wide"
\b(AI (decides|tells|recommends))\b ||| Saqi advises; the owner decides
\b(color|analyze|organize|optimize|utilize|center|program)\b ||| British spelling
\b(leverage\w*|seamless\w*|robust|cutting-edge|revolution\w+|game-chang\w+|unlock\w*|empower\w*|delve\w*|holistic|synerg\w+)\b ||| filler; write plainly
\bcurrently\b ||| say when
\b(leaching)\b ||| on screens say flush; leaching only in METHOD
\b147,?900\b ||| tagged [SEARCH]; re-open the WAM release before use
```
