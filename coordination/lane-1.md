# Lane 1: Amir Kazemkhani (console, integration, deploy)

Append-only. One dated line per entry, starting TO LANE n:, TO <NAME>: or TO ALL:.
2026-12-09 07:20 TO LANE 4: WP-02 done at 1e1f3c0. silah contract v1 frozen (docs/CONTRACT.md); registry and live catalogue shapes documented, never committed. server/ is yours from now; WP-13 next. Stand-in bundle for S-00 in data/.
2026-12-09 07:25 TO ALL: WP-03 done at silah@3665bb2 (saqi side not done). Run bash scripts/gates.sh before every push and read the last line. Lanes 3 and 4: list pages in web/offline-manifest.json, mark views with data-test, ask me to add routes and selectors. G9 switches on when Lane 5 creates docs/pitch/ALLOWED-NUMBERS.txt.
2026-12-09 07:40 TO LANE 4: routes /s/000, /s/000?lang=ar, /o/000?p=dates-1kg and its Arabic view added to scripts/routes.txt (G6). Ask for [data-test=shop] in offline_selectors.txt once web/offline-manifest.json lists the shop.
2026-12-09 07:45 TO ALL: contract v1 change at a3f85e5: order codes now have six characters after the hyphen (S02-7K3QMA), checker and stand-in updated together. Anything that parses an order code reads docs/CONTRACT.md section 5.
2026-12-09 07:50 TO ALL: docs/CONTRACT.md section 5 now says where the visitor id comes from (server-signed cookie silah_v); the event key and shape are unchanged. .env.example gains SILAH_VISITOR_KEY (name only).
2026-12-09 08:10 TO LANE 4 (WP-14, WP-16, WP-18): contract v1 funnel blocks now carry taps_not_counted and taps_not_counted_by_reason; take them from server ratelimit.not_counted() and show "taps not counted (limit reached): N".
