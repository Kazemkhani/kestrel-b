# Libraries used by shipping/

No new library was added for this feature. Every one below was already a dependency in `pyproject.toml`, with its version pinned in `uv.lock`. Versions are as pinned on 10 December 2026.

| Library | Version | Licence | Used for | Where |
| ------- | ------- | ------- | -------- | ----- |
| httpx | 0.29.0 | BSD-3-Clause | Asynchronous HTTPS calls to the four carrier sandboxes, OAuth token calls, `MockTransport` in tests | `shipping/carriers/`, `shipping/quote.py`, `tests/shipping/` |
| FastAPI | 0.166.0 | MIT | The `/ship-quote` route | `server/app.py` |
| Starlette (through FastAPI) | 1.10.0 | BSD-3-Clause | `TestClient` in the route tests | `tests/shipping/test_ship_route.py` |
| pytest | 9.2.0 | MIT | The tests | `tests/shipping/` |

Python standard library modules: `asyncio` (parallel calls, the 5-second limit), `collections.OrderedDict` (the cache), `hashlib` (token cache keys), `html` (escaping), `json`, `logging` (one filter that blanks the DHL account number out of httpx log lines), `re`, `uuid`, `datetime`, `dataclasses`.

No carrier SDK is used. Each adapter is about 100 lines of plain HTTPS, so the request and the parsing are visible and testable.

Carrier APIs (not libraries, listed so the terms can be read before any live use):

| API | Test system used | Terms read |
| --- | ---------------- | ---------- |
| Aramex Shipping Services API, Rate Calculator v1.0 | `ws.dev.aramex.net` | not yet |
| DHL Express MyDHL API v2, rates | `express.api.dhl.com/mydhlapi/test` | not yet |
| FedEx Rates and Transit Times API v1 | `apis-sandbox.fedex.com` | not yet |
| UPS Rating API v2409 | `wwwcie.ups.com` | not yet |
