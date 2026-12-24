# Silah data contract, version 1

Contract version 1, frozen on 9 December 2026. It changes only in one commit with the checker (`contract/check.py`) and the stand-in generator (`funnel/standin.py`). A key may be added, never removed or renamed.

Source: pack file `05-ARCHITECTURE.md` sections 6.1, 6.3 and 6.4, written out here in full, with the exact shapes the checker enforces. Where this file adds a key that section 6.3 does not name, the line says "added at v1" and why.

## 1. Rules for every file

1. JSON, UTF-8, keys in lower case with underscores. Positions are `[longitude, latitude]`. Times are ISO 8601 in UAE time with the offset, for example `2026-12-12T07:00:00+04:00`.
2. Every file has a top-level `"fixture": true` or `false`, and every file in one bundle has the same value. Since 16 December 2026 the pages show no band; the sample shop says "Sample shop, made for the Tatweer Hackathon." in its footer.
3. **Every number that can reach a screen is a number object:**

```json
{
  "value": 30.0,
  "unit": "AED",
  "kind": "measured",
  "source": "stated by the seller on 12 December 2026"
}
```

- `kind` is `"measured"` (a person or an instrument measured it, or a seller stated it and we wrote it down as said) or `"simulated"` (the team calculated, estimated or invented it). Nothing else.
- `assumption` is required when `kind` is `"simulated"`: one plain sentence.
- `source` says who measured or calculated it, from what, and when.
- A missing value is `"value": null` with a `"why_missing"` sentence. Never 0, never an empty string.
- A series carries `kind`, `unit` and `source` once, at series level, with `years` and `values` arrays of equal length.

4. Measured and simulated are never combined into one displayed number. A calculation that uses both is `simulated`, and its `assumption` names which inputs were measured.
5. Nothing that identifies a person: no names, no phone numbers, no faces, no vehicle plates, no exact home locations. Sellers are `S-01`, `S-02`; testers are roles. No string anywhere in a bundle may hold a run of 9 or more digits beginning `971` or `05`, except the placeholder `971000000000`.
6. A screen ignores keys it does not know. A screen relies only on what the checker checks.
7. Every file is written by a program, never by hand, except `data/proof/tests.json`, which Lane 5 enters from the field forms through a small entry script that validates it.
8. **Where the stand-in lives.** The stand-in bundle is generated into `fixtures/bundle/` from invented inputs in `fixtures/inputs/` by `uv run python -m funnel.standin --out fixtures/bundle`, and committed. `data/` holds an installed copy (fixture true) until real data replaces it; `--install` never overwrites a real bundle. Gate G4 regenerates `fixtures/bundle/` and compares it byte for byte.

## 2. The Silah bundle

| File                                           | Holds                                                                                                                                                                                                                                     | Written by                            |
| ---------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- |
| `data/meta.json`                               | `contract_version` ("1"), `fixture`, `product` ("silah"), `built_at`, `commit`, `period` (`from`, `to`), `sources` (a list: `id`, `publisher`, `product`, `fetched`, `terms`, `credit_line`), `languages` (the visitor languages offered: `ar`, `en`, `hi`, `ur`, `ml`, `ru`, `zh` since 10 December 2026; `tl` stays a known code) | funnel (Lane 4)                       |
| `data/sellers/<seller_code>.json`              | see section 2.1                                                                                                                                                                                                                           | onboard (Lane 4), checked by a person |
| `data/stickers.json`                           | see section 2.2                                                                                                                                                                                                                           | onboard                               |
| `data/funnel.json`                             | see section 2.3                                                                                                                                                                                                                           | funnel                                |
| `data/arcs.json`                               | see section 2.4                                                                                                                                                                                                                           | funnel                                |
| `data/morning/<seller_code>/<YYYY-MM-DD>.json` | the seller's morning line: `seller_code`, `date`, `counts_used` (number objects), `text_ar`, `text_en` (English gloss for judges), `audio` (path or `null`), `text_checked_by_role` (`null` until a native speaker checks it)             | morning (Lane 4)                      |
| `data/summary.json`                            | `headline`: a list, each `id`, `number` (a number object) and `points_to` (the file and JSON pointer it comes from, for example `funnel.json#/total/after_24h_enquiries_confirmed`)                                                       | funnel                                |
| `data/proof/tests.json`                        | `tests`: the real-people tests (format in pack file `07-EVIDENCE-PLAN.md` section 9). Optional until the first test                                                                                                                       | entry script (Lane 5)                 |

### 2.1 `data/sellers/<seller_code>.json`

| Key                            | Holds                                                                                                                                                                                                                                   |
| ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `seller_code`                  | `S-00` to `S-99`; must match the file name. Added at v1 so a file read from the live catalogue knows whose it is                                                                                                                        |
| `stall_name`                   | `{"ar": ..., "en": ...}`: the stall name as the seller chooses it. Added at v1: pack file `04-PRODUCT-SILAH.md` section 4 puts it on the shop page                                                                                      |
| `market`                       | `name_en`, `name_ar`, `town`                                                                                                                                                                                                            |
| `stall_kind`                   | `dates`, `food`, `craft` or `other`                                                                                                                                                                                                     |
| `products`                     | a list, each: `product_id`, `names` per language (`{"ar": ..., "en": ...}` at least), `price` (number object, unit `AED`, source "stated by the seller on <date>"), `unit_label` per language, `photo` (path under the site, or `null`) |
| `intro_ar`                     | the seller's own words from her voice note, as transcribed and checked                                                                                                                                                                  |
| `intro_en`                     | English gloss of `intro_ar`. Added at v1: the English shop page shows her words                                                                                                                                                         |
| `delivery`                     | `{"ar": ..., "en": ...}`: how she delivers today, in her own words. Added at v1: pack file `04-PRODUCT-SILAH.md` section 4 puts it on the shop page                                                                                     |
| `machine_translated_languages` | the languages whose text was machine translated and not yet checked                                                                                                                                                                     |
| `consent_tier`                 | as recorded at onboarding, or `null` for the stand-in seller                                                                                                                                                                            |
| `voice_playable`               | true only if she agreed that visitors may hear her voice note; otherwise her words show as text                                                                                                                                         |
| `voice_note`                   | path to the audio, or `null`. Added at v1: the page needs a path when `voice_playable` is true                                                                                                                                          |
| `stickers`                     | the sticker numbers bound to her, as strings (`"001"`)                                                                                                                                                                                  |
| `status`                       | `open` or `closed`. Added at v1: a closed seller's stickers show "This seller's page is closed", never another seller                                                                                                                   |

#### 2.1.1 Voice-made entries (keys added at v1 on 10 December 2026)

An entry made by voice to shop (`onboard/`, one Arabic voice note and up to six photos) carries these extra keys. A screen that does not know them ignores them; the checker checks them whenever `made_by` is present.

| Key | Holds |
| --- | ----- |
| `made_by` | `speech_to_text` and `text_model` (the model ids, as in `docs/MODELS.md`), `made_at`, `approved_at`, `read_back_sha256` (the draft that was read back and approved) |
| `transcript_ar` | optional, and absent by default: the machine transcript of her voice note, with anything phone-shaped removed (digits of any script with any separators, or digits said one by one). Published only for the invented stand-in (`--publish-transcript` with `--standin`; the pipeline refuses it for any other seller, and the checker refuses `transcript_ar` on an entry with any price not of kind `simulated`); a real seller's page shows the short `description` she heard in the read-back and approved, never her transcript |
| `arabic_checked_by_role` | `null` until a native Arabic speaker checks the transcript and the Arabic names |
| `languages` | the languages this entry offers: `ar` and every language with a translation |
| `description` | language code to a short description worded by the language model from her transcript, read back to her and approved. It may not hold a number her transcript does not hold. `intro_ar`, `intro_en` and `intro` carry the same text |
| `intro` | language code to the approved description (`intro.ar` equals `intro_ar`; the others are machine translations) |
| product `quotes` | `name`, `unit` and `price`: her exact words, copied from the transcript (`unit` or `price` is `null` when she did not say one). Present only with `transcript_ar`, on the invented stand-in (changed 23 December 2026). A real seller never hears them in the read-back, so `approve` leaves them out of her entry, her page never shows them, and the checker refuses an entry that holds them. They stay in her private draft |
| product `unit_why_missing` | a sentence, present when she said no unit; `unit_label` is then `{}` |

**The traceability rule.** The language model only points at her words. Code (`onboard/numbers.py`, `price_in_transcript`) reads the price from `quotes.price`; the model never writes a price value. A price quote is accepted only if it stands in `transcript_ar` and covers exactly one whole number expression there (words joined by "and", teens, hundreds and digits are one expression), with no number word directly before or after it, and the value read from the quote equals the value of that whole expression. So a quote cannot cut "خمسة وثلاثين" (35) down to "ثلاثين" (30), or "مية وخمسين" (150) down to "خمسين" (50). Added after an automated review on 10 December 2026. A product whose `quotes.price` is `null` has `price.value` `null` with a `why_missing` sentence, never an invented number. The checker runs the same rule on the stand-in's published entry. For a real seller the drafting step has run it on the private transcript, before the read-back she says yes to. Translations of a name, unit, description or her words are discarded if they hold a digit-written number the Arabic source does not hold. Every translation is listed in `machine_translated_languages` and shown with "Machine translated, not yet checked by a native speaker".

**Nothing is published without approval.** A draft lives only in `var/onboard/<seller_code>/` (gitignored). It reaches the live catalogue (section 3) only through `onboard approve --approve --sha <read_back_sha256>`, after the read-back in Arabic.

### 2.2 `data/stickers.json`

`stickers`: a list with exactly one entry for every number `001` to `060`, and optionally `090` to `099`. Each entry: `number` (string), `seller_code` (or `null`), `bound_at` (time, or `null`), `placement` (`stall`, `box` or `spare`). Stickers `090` to `099` are printed separately for rehearsals and the hall demo and may be bound only to seller codes `S-90` to `S-99`; seller codes `S-90` to `S-99` may be bound only to them. Sticker `000` is never in this file (see section 4).

### 2.3 `data/funnel.json`

`period` (`from`, `to`), `excluded` (number objects: `team_device_events`, `fixture_events`), `total` and `by_seller` (seller code to the same shape as `total`). The shape of `total`, each a number object: `stickers_placed`, `unique_scans`, `languages_chosen` (language code to a number object), `order_taps`, `enquiries_confirmed`, `orders_confirmed`, `after_24h_taps`, `after_24h_enquiries_confirmed`, `taps_not_counted` (taps the server did not count because a rate limit was reached), and `taps_not_counted_by_reason` (`sticker_limit`, `visitor_limit` or `unsigned_limit` to a number object). Added at v1 on 9 December 2026 so that suppression by a limit is never silent.

### 2.4 `data/arcs.json`

`stalls`: each `seller_code`, `point` (`[longitude, latitude]` or `null` with `point_why_missing`). `arcs`: each `seller_code`, `to_emirate`, `to_point` (the emirate's main city point from Natural Earth's populated places, never a precise visitor point, or `null` with `to_point_why_missing`; `al_dhafra` is drawn as a ring around the stall, "still in Al Dhafra"), `count` (number object), `kind`, `source` (either "visitor tapped their emirate" or "seller reported where the order went").

## 3. Live catalogue during the field days

A seller onboarded at a stall must go live without a redeploy. The server therefore reads each seller's catalogue from `gs://<project>-silah-private/catalogue/<seller_code>.json` (cached for 60 seconds), the same shape as `data/sellers/<seller_code>.json`, falling back to `data/sellers/` in the image and offline. On a laptop (`OFFLINE=1`) the live catalogue is `private/catalogue/<seller_code>.json` (gitignored), and her voice note and photos are `private/media/<seller_code>/` (in the cloud `media/<seller_code>/` in the same bucket), served at `/m/<seller_code>/<file>` only while her entry is open and names that file. Only `onboard approve` writes there (section 2.1.1), and only the files the approved entry names: her voice note only when `voice_playable` is true, and each product's photo. Each evening Lane 4 exports the public fields (never the number or the token) into `data/sellers/` with `funnel/export.py` and commits them, so the repository always holds what visitors saw.

The seller's morning line, live, is written to `gs://<project>-silah-private/morning/<seller_code>/<date>.json` (and its audio) so the seller page shows it without a redeploy; it is exported with the catalogue each evening into `data/morning/`.

## 4. Sticker `000`, rehearsal codes and the evidence period

Sticker `000` is never printed: the server resolves it to the stand-in seller `S-00` read from `fixtures/bundle/sellers/S-00.json`, and its button shows the Arabic order text, with a WhatsApp link that holds no number (changed on 23 December 2026). It is the Check-in 2 link (`<silah url>/s/000`) and the safe rehearsal route. Seller codes `S-90` to `S-99` (stickers `090` to `099`) are reserved for rehearsals and the hall demo; their WhatsApp number in the registry is a teammate's, with consent. Their events appear on `/api/live` under `demo` and on the arcs map labelled "demo in the hall", and are excluded from every evidence count. The evidence period is 12 to 19 December 2026; events after it are reported separately, never added. Inside the stand-in bundle `S-00` may also be bound to stickers `001` to `003` for tests; on the live service the private registry alone decides every binding.

## 5. Events (never in the repository)

One JSON object per event, written by the server to `gs://<project>-silah-events/events/<YYYY-MM-DD>/<time>-<random>.json`, or to `var/events/` (gitignored) when running locally. `contract/check.py` exposes `check_event()` for this shape.

```json
{
  "event_id": "random 16 hex characters",
  "ts": "2026-12-12T17:42:10+04:00",
  "type": "scan | lang | emirate | tap | confirm",
  "sticker": "014",
  "seller_code": "S-02",
  "product_id": "khalas-1kg or null",
  "lang": "ar | en | hi | ur | ml | ru | zh | tl or null",
  "emirate": "al_dhafra | abu_dhabi | dubai | sharjah | ajman | uaq | rak | fujairah | outside_uae | null",
  "visitor": "random id issued by the server in a signed cookie, kept in the visitor's own browser; null if absent or wrongly signed",
  "order_code": "S02-7K3QMA on a tap or confirm, else null",
  "confirm": "received | answered | sold | null",
  "team_device": false,
  "fixture": false
}
```

**Several products in one order (23 December 2026).** `/o/<n>?i=khalas-dates:2,date-syrup:1` is one tap with one order code. Its event keeps this shape: `product_id` is the first product of the list, so a tap still counts orders, not products. A tap whose address holds an order code (`c=`) with the server's signature for it (`s=`) is the same order shown again and writes no event.

**Order code.** The seller code without its hyphen, a hyphen, and six characters from the alphabet `23456789ABCDEFGHJKLMNPQRSTUVWXYZ` (no 0, O, 1 or I), for example `S02-7K3QMA`. Made at the tap. About 1.07 billion codes per seller, so a repeat is negligible at festival scale; the server also refuses a repeat among its most recent codes, held in a bounded store.

**What the buyer saw travels with the order (23 December 2026).** `k` on `/o/<n>` holds one mark for each product of `i`, in order, and the form's hidden `mark` holds one: eight hex characters of a hash over the product's id, Arabic name, Arabic unit and price (`server/order.py`, `mark`). If a mark differs from the shop as it is now, the tap goes back to `/s/<n>?i=...&new=1` (303), which says that a price or a product changed and is not a scan, and the form is shown again with the reason `changed` (400). Nothing is counted, sent or stored. With no mark (an old link, a shop without scripts) nothing is compared. An order may hold up to 12 different products, as many as a shop. `POST /api/orders` answers `wait` over a limit of 3 orders or 20 tries a minute, `day` over 10 orders a day, and `busy` only when the seller's own limit or list is full.

**A product's id never comes from its place in the list (23 December 2026).** With no usable English name it is `p-` and eight hex characters of a hash of her Arabic name and unit (`onboard/pipeline.py`, `_slug`), so a shop made again in another order keeps each product's address.

**A code is used again only by the visitor it was given to (23 December 2026).** The server signs every code it hands out, with the visitor key, over the code, the visitor id and the seller code (`server/visitor.py`, `sign_order`). The signature travels beside `c` as `s`, and beside the form's hidden `order_code` as `order_sig`. A code with a missing or wrong signature is ignored: the order goes through under a new code and the tap is counted as usual. Otherwise a stranger could send a buyer a link with a code he chose, and follow her order at `/o/<code>`. A visitor with no valid cookie has no signature, so a change of language gives a new code.

**Visitor id.** The server issues it on the shop page as a cookie (`silah_v`): 16 random hex characters, the issue time in Unix seconds, and an HMAC-SHA256 signature over both, with the key in `SILAH_VISITOR_KEY` (set at deploy time, never in a file; without it the server refuses to start unless `OFFLINE=1`, and the public development key makes every cookie unsigned). An event holds the id only. A tap counts as a signed visitor's only once the cookie is at least 30 seconds old; such taps are counted at most 30 a minute per visitor and 300 a minute per sticker. Taps without a valid, aged cookie share a small bucket per sticker. A limit decides only whether a tap is counted, never whether the page is shown.

**Change on 9 December 2026, before any real event existed:** the order code suffix went from three characters (pack 04 shows `S02-7K3`) to six, after a security review: three characters gave 32,768 codes per seller, so a repeat was likely within a few hundred taps (which would break the join from a seller's confirmation to its tap) and a server that refused repeats could run out. Changed by Lane 1 in one commit with the checker and the stand-in inputs.

No IP address, no user agent string, no precise location, no WhatsApp number of the visitor (the product never sees it) are stored by the application.

**`/api/live`** returns counts only, cached for 10 seconds: `as_of`, `fixture`, `period_from`, `scans`, `taps`, `by_seller` (scans and taps per seller code), `by_emirate`, and `demo` (`scans`, `taps`, `last_emirate`). No visitor id, no order code.

#### 2.1.2 Phone-made entries and `order_via` (keys added at v1 on 16 December 2026)

A seller with a basic phone can build her shop in one Silah call (`docs/PHONE-ROUTE.md` P1). The seller line's tool `POST /api/agent/tools/create_draft_shop` takes her words as the call heard them and the agent's pointers into them (`words_ar`, and per product `name_quote`, `unit_quote`, `price_quote`) and runs `onboard.pipeline.make_draft_from_call`: the same checks as 2.1.1, so every name, unit and price must stand in `words_ar` and code reads every price. On a call the agent itself writes `words_ar`, so these checks cannot catch a word it wrote down wrongly: her protection there is the read-back of every price and her yes. A call keeps no audio and no photo (`voice_playable` is `false`). The draft and her words live only in the private store (`drafts/<seller_code>.json`, deleted on publish, or after 22 days and gone within 30). `POST /api/agent/tools/publish_shop` publishes only with `seller_said_yes: true` and the `read_back_sha256` of the read-back she heard.

| Key | Holds |
| --- | ----- |
| `order_via` | optional: `whatsapp` (the default when absent: "Order on WhatsApp") or `silah_call` (she has no WhatsApp: the button reads "Order", opens a short form, and Silah calls her with each request). It is in the read-back she approves |

## 6. The private registry (shape only, never committed with real values)

`private/registry.json` locally (gitignored) and `gs://<project>-silah-private/registry.json` in the cloud:

```json
{
  "stickers": { "001": "S-01" },
  "sellers": {
    "S-01": {
      "whatsapp": "971000000000",
      "token": "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
      "status": "open"
    }
  }
}
```

- `stickers`: sticker number to seller code.
- `sellers`: seller code to `whatsapp` (digits only, country code first), `token` (32 random characters, the seller page address `/seller/<token>`) and `status` (`open` or `closed`).
- The placeholder number in any fixture is `971000000000`, which is not a dialable UAE number. `fixtures/registry.example.json` is the only committed file that holds the shape with values, and it holds only the placeholder and a token of 32 `x` characters.
- The seller's number reaches a visitor's phone only inside the `wa.me` redirect after a tap. It is never in the repository, never in a page's HTML, never in a log.

## 7. What every screen must show

| Situation                                   | Words on screen (English; Arabic beside it on resident-facing screens)                                                       |
| ------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| Bundle is a fixture                         | STAND-IN DATA, NOT A RESULT                                                                                                  |
| A simulated number                          | the number, then "estimate:" and its one-sentence assumption, no smaller than 14 px                                          |
| A measured number                           | the number, then "measured" and the date and who measured it, by role                                                        |
| A machine-translated text                   | "Machine translated, not yet checked by a native speaker"                                                                    |
| A recording played instead of a live result | "Recorded on <date>. Not live."                                                                                              |
| Map views                                   | the credit lines from `data/meta.json`                                                                                       |
| Wherever funnel counts are shown (evidence card, seller page) | "taps not counted (limit reached): N" |
| Every product page footer                   | "Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor." |

## 8. Phone-first private records (added 16 December 2026, never in the repository)

In the private store (`server/private_store.py`): `gs://<private bucket>/<name>` in the cloud, `private/<name>` on a laptop (gitignored).

- `orders/<order_code>.json`: one buyer's request on a `silah_call` shop. `status` is `waiting` when sent; only the seller's own yes on her Silah call (`set_order_status` with `she_said_yes: true` and `speaking_with_seller: true`: only she herself answers) makes it `accepted` or `changed` (`quantity_accepted` fewer than asked); her no makes it `declined`. Before saving, the server reads the conversation the voice service sent with the call (`conversation`, never stored): the item, the amount and the price must have been read to her last, and her last words must be a clear yes (`server/heard.py`). If not, the answer has `saved: false` and the words to read to her, and nothing changes. It is answered once: the same answer sent again succeeds and changes nothing, and a different one is refused (409) with what stands (`recorded_status`, `recorded_quantity` and a sentence to say). The same form sent twice by the same visitor is one order. Also `product_id`, `product_names`, `unit_label`, `price_value`, `quantity`, `deliver_to` (a town key), `visitor` (the signed cookie's random id: requests need a signed cookie at least 30 seconds old, at most 3 a minute and 10 a day per visitor, 60 an hour per seller, and at most 3 waiting per visitor per seller; a call reads at most 10, each visitor's newest first), `runner` (`R-nn` or `null`), `pickup_note`, `picked_up_at`, `handed_over_at`, `history`. No name and no phone number. The buyer's page `/o/<order_code>` reads only this record.
- `buyers/<order_code>.json`: the buyer's `name`, `phone`, `consent`, `visitor` (the same random id as on the order, so one person's form can never replace another's) and `delete_after` (22 days after the request: the bucket keeps a deleted file 7 more days, so nothing is left after 30). Not read after that day. Deleted by `orders.purge()`, which runs when a shop page or an order page is opened, at most once an hour, and by `python -m server.orders purge`. She never receives these details: `python -m server.orders contact` lists the orders whose buyer the Silah team must contact (she said no, or yes with no runner), each with what to tell the buyer; `--details` adds the buyer's name and number to that terminal only, and `python -m server.orders contacted <code>` takes an order off the list once the buyer is reached. Shown only on the runner's page `/r/<token>`, for the orders that runner carries.
- `calls/<seller_code>.json`: the times Silah called her, and `stopped_at` when she asked not to be called again (`python -m server.calls stop`, run by a teammate); no call to her is due or can be placed after that.
- `stage/<seller_code>.json` (added 23 December 2026): one seller's call shown on the hall screen (`server/stage.py`). It exists only after a teammate runs `python -m server.stage open --seller S-nn --she-agreed`. Holds `name_ar` and `name_en` (the names she agreed to), `opened_at` and `opened_exactly`, `expires_at` (three hours later), `opening` (the hash of a random id made for this opening and signed into its key, so closing or opening again ends every earlier key) and `events`: for each product its name, its price words and one phrase of at most ten words cut from hers (`server/wall.py`; the rest of what she said is never stored here), the prices, her sticker pages. No number, no buyer. `python -m server.stage close` deletes it, and an event still being stored is then dropped: each one is written only over the version of the file that was read; `orders.purge()` deletes it once it has ended; the bucket keeps a deleted file 7 more days. `GET /api/stage` answers only the key for that opening (`X-Silah-Stage`), and 404 to anything else.
- A request is never a sale and never an event type: its tap is the usual `tap` event (section 5) with the same order code.

The registry (section 6) gains optional keys for this: on a seller, `phone` (E.164, used only to place Silah's call to her), `call_time` (`HH:MM`, the daily call she chose), `market` (`name_ar`, `name_en`, `town`) and `runner` (the runner code who carries her orders); and a top-level `runners` map, runner code `R-nn` to `token` (32 characters, the page `/r/<token>`) and `status`. Tests use the stand-in runner `R-00` and fictional 555 numbers only.
