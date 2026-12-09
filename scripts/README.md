# scripts/

Lane 1. The gates, the guard, the build and (WP-04) the deploy.

## The gates

`bash scripts/gates.sh` runs every check and ends with exactly one line: `ALL GATES PASS` or `GATES FAILED: <names>`. Exit code 0 only on pass. `bash scripts/gates.sh --fast` runs G1 to G4 and ends `FAST GATES PASS`. Read the last line bare, never through a pipe that hides the exit code. A missing script or suite is a FAIL, never a skip. Logs are in `var/gates/`, smoke screenshots in `var/screens/` (both gitignored). Every run deletes `dist/` first and G5 rebuilds it.

| Gate | Name | Run it alone |
| ---- | ---- | ------------ |
| G1 | GUARD: no key, phone number, `.env`, big file or `private/`/`var/` path tracked or staged | `uv run python scripts/guard.py` |
| G2 | CONTRACT: `data/` and `fixtures/bundle/` pass the v1 checker | `uv run python contract/check.py data/` |
| G3 | TESTS: every pytest suite | `uv run pytest -q` |
| G4 | STANDIN: the stand-in generator reproduces `fixtures/bundle/` byte for byte | `uv run python -m funnel.standin --out var/x && diff -r var/x fixtures/bundle` |
| G5 | BUILD: `dist/site/` and `dist/silah-offline.html` | `uv run python scripts/build.py` |
| G6 | SMOKE: every route in `routes.txt` at 1280x720 and 390x844 on the local server, no console error, no failed request, stand-in band when the bundle is a fixture | `uv run python scripts/smoke.py` |
| G7 | OFFLINE: the single offline file with the network blocked shows every selector in `offline_selectors.txt` | `uv run python scripts/offline_check.py` |
| G8 | CLAIMS: no sentence from the `forbidden` block of `docs/RULES.md` in `web/`, `docs/pitch/`, `README.md`, `console/`, `room/` | `uv run python scripts/claims.py` |
| G9 | NUMBERS: off until `docs/pitch/ALLOWED-NUMBERS.txt` exists (WP-22) | `uv run python scripts/numbers.py` |

`bash scripts/install-hooks.sh` installs a pre-commit hook that runs the guard. It never sets `core.hooksPath`; if a global hooks folder replaces `.git/hooks` and does not chain to it, the script says `HOOK NOT ACTIVE` instead of `HOOK INSTALLED`.

The browser gates use Playwright's Chromium driver with Google Chrome when it is installed in the usual macOS place or named in `SILAH_CHROME`; otherwise run `uv run playwright install chromium` once.

## The offline asset map (for Lanes 3 and 4)

List your pages and assets in `web/offline-manifest.json`: `{"entry": "shop/offline.html", "assets": ["shop/shop.css", "data/sellers/S-00.json"]}`, paths relative to the built site (`web/` is the site root; `data/` is under `data/`). The build inlines every listed asset into the entry page as `window.SILAH_ASSETS` (text as text, binary as a `data:` URL). In the page, read an asset from that map when it is present, else fetch it. Mark the main element of each view with a `data-test` attribute (for example `[data-test=shop]`), then ask Lane 1 in `coordination/` to add your routes to `routes.txt` and your selectors to `offline_selectors.txt`.
