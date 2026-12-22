# shipping/: shipping test prices at /ship-quote

A seller in Liwa, Mezaira'a, Madinat Zayed or Ghayathi picks where the parcel goes (a UAE city, or a main city in Saudi Arabia, Oman, Qatar, Bahrain or Kuwait) and a weight from 1 to 5 kg. The page asks Aramex, DHL Express, FedEx and UPS at the same time and shows, for each: the price in AED labelled "test price", the days in transit, or "not available from this town". English at `/ship-quote`, Arabic (a whole right-to-left page) at `/ship-quote?lang=ar`. Prices appear only after the visitor presses "Get test prices" (the button sends `go=1`); a link with `town`, `city` and `kg` but no `go` only fills in the form.

**Switched off on the site** (since 23 December 2026): the page answers 404 unless `SILAH_SHIP_QUOTE=1` is set, and nothing links to it. No carrier has ever been asked, so every price the page can show today is one we invented (`fixtures/`), and it stood under real carriers' names. The code stays for later; the links come back only when real answers do.

The page wears the Silah brand (`docs/DESIGN.md`): the title on a Sand Light field stitched like the felt sticker, a plain form with weight chips, and the prices on a parcel tag.

Silah does not book, carry or take payment for parcels. When carrier keys are set, prices come from each carrier's **test system** (sandbox), not from a live account, so they are for comparing only.

## Run it

```
SILAH_SHIP_QUOTE=1 OFFLINE=1 uv run uvicorn server.app:app --port 8080
# open http://localhost:8080/ship-quote
# or  http://localhost:8080/ship-quote?town=ghayathi&city=dubai&kg=2&go=1
# or  http://localhost:8080/ship-quote?town=liwa&city=riyadh&kg=2&lang=ar&go=1
uv run pytest -q tests/shipping
```

With `OFFLINE=1`, or when a carrier's keys are not set, that carrier answers from the example response in `fixtures/`, and the page says "Example response kept in the repository, not live" under it and shows the STAND-IN DATA band.

## Keys

Keys are read from environment variables when a request is made. None is in the repository. A carrier is asked live only when all its variables are set and `OFFLINE` is not `1`.

| Carrier | Variables |
| ------- | --------- |
| Aramex | `ARAMEX_USERNAME`, `ARAMEX_PASSWORD`, `ARAMEX_ACCOUNT_NUMBER`, `ARAMEX_ACCOUNT_PIN`, `ARAMEX_ACCOUNT_ENTITY`, `ARAMEX_ACCOUNT_COUNTRY` |
| DHL Express | `DHL_API_KEY`, `DHL_API_SECRET`, `DHL_ACCOUNT_NUMBER` |
| FedEx | `FEDEX_CLIENT_ID`, `FEDEX_CLIENT_SECRET`, `FEDEX_ACCOUNT_NUMBER` |
| UPS | `UPS_CLIENT_ID`, `UPS_CLIENT_SECRET`, `UPS_ACCOUNT_NUMBER` |

How keys are kept out of sight:
- Nothing in `shipping/` logs. A failed call becomes "Could not get a test price"; the exception text is dropped, because it can carry a URL or a header.
- httpx logs every request URL at INFO. DHL needs the account number in the URL, so a filter on the `httpx` logger replaces it with `REDACTED`.
- OAuth tokens (FedEx, UPS) are cached under a hash of the client id and secret, never under the keys themselves.
- The adapters only know the sandbox hosts. Redirects are not followed, so a key is never sent to another address.
- Each carrier's sandbox is asked at most 30 times a minute from this server (`SANDBOX_ASKS_PER_MINUTE` in `quote.py`; cached answers do not count). Past that the carrier shows "Could not get a test price" until the minute is up, so stepping through every town, city and weight cannot get the keys throttled.
- `python -m shipping.record` replaces a field only when a whole word of its name names an account or a credential (Account, Pin, Password, User, Client, Secret, Token, Key, shipper number), so a field such as `ShippingCharges` keeps its value.
- `tests/shipping/test_ship_quote.py` sets distinctive fake keys and checks that none appears in the logs (at DEBUG), in a Quote or on the page, on success and on failure.

## How it works

| File | Does |
| ---- | ---- |
| `places.py` | The four seller towns, 18 destinations in six countries, the 1 to 5 kg limit; checks the form values |
| `carriers/aramex.py`, `dhl.py`, `fedex.py`, `ups.py` | One adapter each: `ask()` sends the sandbox request, `parse()` reads the answer into a Quote |
| `quote.py` | Asks every carrier at once (`asyncio.gather`), 5 seconds each including the OAuth token, caches the answers |
| `cache.py` | Prices and "not available" are kept 15 minutes (at most 2,048 answers, oldest dropped first). Timeouts and errors are not kept |
| `examples.py`, `fixtures/` | Example answers per carrier: `ok.json` (inside the UAE), `ok_abroad.json` (to a neighbouring country) and `not_available.json`, read by the same `parse()` |
| `page.py` | The HTML in English or Arabic: a plain GET form, the parcel tag, the About panel; no JavaScript, no request to another address. Its styles are the "What delivery costs" block in `web/shop/shop.css` |
| `record.py` | Records a real sandbox answer into `fixtures/`, keys and account fields replaced with `REDACTED` |

Choices made in the adapters:
- The cheapest product with a price in AED is shown. A price in another currency is treated as unusable; we never convert currencies.
- Aramex: domestic overnight parcel (ProductGroup DOM, ProductType ONP). Its rate answer has no transit days, so the page says "days not given by the carrier".
- DHL asks for box sizes. Every request uses one 30 x 20 x 15 cm box.
- "Not available" is read from what the carrier says: Aramex and DHL messages about the service area, DHL HTTP 404 or an empty product list, FedEx codes containing NOSERVICE, UPS error 111210. Anything else that is not a price is "Could not get a test price". A FedEx outage (SERVICE.UNAVAILABLE.ERROR) is an error, not "not available".
- The planned pickup day is the next weekday (UAE weekend: Saturday and Sunday).
- FedEx writes the UAE dirham as `DHS`; a total in `DHS` or `AED` is read as dirhams.

To a neighbouring country:
- Aramex: ProductGroup EXP, ProductType PPX (priority parcel express). DHL: `isCustomsDeclarable=true`. FedEx: one commodity line. UPS: the destination country only.
- Aramex and FedEx are told the parcel holds "dates and date products" worth 100 AED for customs (`CUSTOMS_VALUE_AED`, `CONTENTS` in `places.py`). Both are assumptions, stated in the page's About panel.
- Prices do not include duties or taxes, and the page says so. Food sent abroad must meet the destination country's customs and food rules; the page says that too.

## The fixtures are examples, not recordings

On 10 December 2026 no sandbox keys were available, and `ws.dev.aramex.net` did not answer within 12 seconds (Aramex's shared public test account could not be used to record). So every file in `fixtures/` is an example in the shape each carrier's documentation gives, with an invented price, and says so in its `about` field (`"recorded": null`).

`fixtures/coverage.json` is stand-in data: it makes FedEx "not available" from Mezaira'a and Ghayathi and UPS from Ghayathi, only so the page and the tests show that case offline. It is not any carrier's real coverage.

To replace an example with a recording, set one carrier's variables and run:

```
uv run python -m shipping.record --carrier dhl
uv run python -m shipping.record --carrier ups --town ghayathi --name not_available
```

Then run `bash scripts/gates.sh` (G1 checks the new file for keys and phone-shaped numbers) and read the diff before committing.

## Open

- No live sandbox call has been made yet: each carrier needs a developer account and keys.
- The endpoint shapes follow each carrier's published documentation; the first live call per carrier should be checked against the adapter's tests.
- The Arabic on the page, and the "What delivery costs" link in the shop's seven languages, are machine translations, not yet checked by native speakers.
- Whether each carrier's sandbox quotes a Gulf destination with these request shapes is untested until there are keys.
