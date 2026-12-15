Lane 4. Builds data/funnel.json and data/arcs.json from events and confirmations; funnel/standin.py writes the stand-in bundle.

`funnel/live.py` counts the real funnel from the server's events (`uv run python -m funnel.live [--json out.json]`) with the same rules as the stand-in: team devices left out, a tap is never an order, an enquiry is an order code the seller confirmed on her page, an order is one she marked sold. Sticker `000` and the hall demo (`090` to `099`) are reported apart. Every number is measured.
