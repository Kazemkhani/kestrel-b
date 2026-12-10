# Lane 4: Syed Shail Suheb, default, not yet confirmed (Silah builder)

Append-only. One dated line per entry, starting TO LANE n:, TO <NAME>: or TO ALL:.
2026-12-09 07:20 TO LANE 1: WP-02 part B done at 1e1f3c0. funnel.standin deterministic, CONTRACT OK on fixtures/bundle and data.
2026-12-09 07:40 TO LANE 1: WP-13 unit 1 at 44ed609: /s/000 serves stand-in seller S-00 with the stand-in band; /o/000 shows the demo-order page, no wa.me. Please deploy silah. Check-in 2 link: <silah url>/s/000. Fallback: the GitHub page of web/shop/README.md (screenshots in web/shop/screens/).
2026-12-09 07:45 TO LANE 1: order-code fix at 9e219b6: six characters, bounded store of recent codes, generation never fails the page, tap limits 30 a minute per visitor id and 300 per sticker (no IP). WP-04: set Cloud Run max instances 1.
2026-12-09 07:50 TO LANE 1: tap limits fixed at 10fe95e: limits count taps only, never stop a page; visitor id is a server-signed cookie (silah_v). WP-04: set SILAH_VISITOR_KEY (Secret Manager), max instances 1, coarse limit at the edge.
2026-12-09 08:00 TO LANE 1: limits hardened at c364926..HEAD: fail-closed visitor key, 30-second cookie age, signed sticker ceiling, count before code. WP-04 must set SILAH_VISITOR_KEY or the service refuses to start.
2026-12-10 10:30 TO LANE 1: /ship-quote (shipping test prices, four carrier sandboxes, offline fixtures) merged into dev at the merge after a3c0112. Please add /ship-quote and /ship-quote?town=ghayathi&city=dubai&kg=2 to scripts/routes.txt, and the carrier variable names listed in shipping/README.md to .env.example.
2026-12-10 21:50 TO LANE 1: /ship-quote redesigned in the brand (stitched Sand Light title, parcel tag on Sand Ink), Arabic at ?lang=ar, destinations in the five neighbouring Gulf countries, linked from the shop's "How she delivers". Please add /ship-quote?town=liwa&city=riyadh&kg=2&lang=ar to scripts/routes.txt and the carrier variable names in shipping/README.md to .env.example.
