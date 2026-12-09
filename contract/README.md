# contract/

Lane 1. The Silah contract v1 checker. Rules in `docs/CONTRACT.md`.

`uv run python contract/check.py <folder>` reads every `.json` under the folder and prints `CONTRACT OK: <n> files, fixture=<true|false>`, or one `CONTRACT FAIL:` line per problem and exits 1.

It checks: a boolean top-level `fixture` in every file, all agreeing; `meta.json` has `contract_version` "1", `product` "silah" and known `languages`; every object with `value` and `unit` is a number object (`kind` measured or simulated, non-empty `source` and `unit`, `assumption` when simulated, `why_missing` when the value is null); every series has `years` and `values` of equal length plus `kind`, `unit`, `source`; the required keys of each known file (meta, sellers, stickers, funnel, arcs, morning, summary, proof/tests); seller files named by their code with prices in AED; `stickers.json` holds exactly `001` to `060`, optionally `090` to `099` bound only to `S-90` to `S-99`, never `000`; and no phone-shaped number anywhere except the placeholder `971000000000`.

`check_event(event)` checks one event object against the event shape (docs/CONTRACT.md section 5). Missing optional files (for example `proof/tests.json`) are not failures.
