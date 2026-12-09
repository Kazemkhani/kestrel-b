# Lane 1 findings

Where a brief and reality disagree, and what was done about it.

## 2026-12-09 WP-02
- Contract v1 adds six seller keys that pack 05 section 6.3 does not name but pack 04 section 4 puts on the shop page or that the server needs: `seller_code`, `stall_name`, `intro_en`, `delivery`, `voice_note`, `status`. Each is marked "added at v1" in docs/CONTRACT.md. Decided before the freeze, so nothing is renamed later.
- The phone rule also catches UAE mobile numbers written with spaces or hyphens (`+971 5x xxx xxxx`, `05x-xxx-xxxx`), not only unbroken runs; the brief's rule alone would miss them.
- `stickers.json` entries are a list of objects with `number`; pack 05 did not fix the shape. Written into docs/CONTRACT.md section 2.2.
- Push to main is blocked on this machine by a hook that needs Amir's session nonce. The session did not fetch the nonce itself: a refusal applies to the goal (pack 06 section 7, fence 8).
