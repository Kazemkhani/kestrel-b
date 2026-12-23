# Silah: read this before touching any page (for any coding assistant)

Silah (صِلة, the tie) is Team Visionary's Track 2 entry for the Tatweer Hackathon, Edition 2. Every screen follows the team's design doctrine.

## Before you change a page

1. Read `docs/DESIGN-DOCTRINE.md` (the doctrine: brand leads, show don't write, immersive and as intuitive as Apple, mobile first, the story rules, check before you ship).
2. Read `docs/DESIGN.md` (how this site applies it: the two rules every screen keeps, palette, type, motion, each page, the swap points).
3. Read `docs/RULES.md` (one word per idea, the sentences we never say; gate G8 checks them).
4. The brand lives in one folder, `web/shop/brand/`: `mark.svg` (the drawn mark, never retyped) and `brand.css` (colours, the one accent, the display face, motion tokens). Use its tokens; never name the accent or a face anywhere else.

## Before you merge

- Screenshot every page you touched at 390 x 844 and 1440 x 900, in English and Arabic, and critique each one as the most demanding designer you know: one idea per screen, one accent, one picture at most, honesty notes in the "About this prototype" panel, nothing that looks like a template or a wall of text. Fix, then look again.
- `bash scripts/gates.sh` must end `ALL GATES PASS`. Heavy runs go through `offload -- bash scripts/gates.sh`.
- If a design change is deliberate, regenerate the design references on macOS with `SILAH_UPDATE_SCREENS=1 uv run pytest tests/web/test_design.py` and look at every new picture before committing it.
- Honesty is one small footer line per page (owner's decision, 16 Dec 2026): "Sample shop, made for the Tatweer Hackathon." on the sample shop and its order page, "Made for the Tatweer Hackathon." elsewhere. No band, no notes panel, no "demo" or "stand-in" words on screen. Numbers keep their sources in the Sources drawer. Never invent a real person or brand: the sample shop (Umm Hamad's Dates, Liwa) is fictional.
- Every top-level folder the server imports or reads must be in `Dockerfile`, `.dockerignore` and `.gcloudignore` (`tests/deploy/test_image_folders.py`).

British English. No em dashes. Never invent a quote, a number or a source.
