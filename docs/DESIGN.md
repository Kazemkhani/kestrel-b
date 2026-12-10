# Silah design

A calm, grown-up small shop with a handmade clay world as its pictures. Written first, before the design pass of 10 December 2026; Saqi follows the same rules (its `docs/DESIGN.md`).

## Principles

1. **One main action per screen.** Home: see the demo shop. Shop: choose, then Order on WhatsApp. Order page: read the message. Notice: nothing to do, said plainly.
2. **Arabic and English are equal.** On the home page they sit side by side (one above the other on a phone) at the same size. In the shop every one of the seven languages is a full page, right to left for Arabic and Urdu, set on `<html dir>`.
3. **Big, quiet, readable.** Body 17 px (Arabic 18 px, line height 1.8). Every product row is one tap target; the order button is 56 px tall and stays in reach at the bottom of the screen while the products are in view.
4. **Never alarm, never guess.** Every honesty line stays: the stand-in band, the machine-translation note, "Where this price comes from", the stand-in voice label, "Silah connects... It does not sell", the student-prototype footer.

## Colour (the Team Visionary family, from the sticker)

| Token        | Hex              | Use                                                                        |
| ------------ | ---------------- | -------------------------------------------------------------------------- |
| Paper        | #F7F3EC          | Every background                                                           |
| Paper raised | #FCFAF6          | The product list and the order message                                     |
| Deep Palm    | #193F38          | Text                                                                       |
| Frond Green  | #486E4E          | The one accent: the order button, the chosen product, the current language |
| Liwa Sand    | #CA824B          | The tied dates and shapes; never text                                      |
| Sand Ink     | #9C5E2E          | The stand-in band and the mark's words (sand that carries words)           |
| Soft text    | Deep Palm at 74% | Captions and notes                                                         |
| Hairline     | Deep Palm at 12% | Dividers                                                                   |

## Type

Noto Sans and Noto Sans Arabic, served from `/shop/fonts/`. Display 34 px (28 px on a phone), heading 20 px, body 17 px, caption 14 px. The mark is the sticker's: two clay dates tied at their tips, with صِلة and SILAH beside them (`server/shop.py`, `MARK`, drawn from `field-kit/STICKER/sticker_v2.py`). Silah has no drawn wordmark yet; until it does, the mark's words stay exactly as on the sticker.

## Shape and depth

Corners: 12 px on controls, 16 px on surfaces, 20 px on pictures. One soft shadow, only on the product list: `0 12px 32px -16px rgba(25, 63, 56, 0.28)`. No gradients, no gloss, no dashed boxes, no pill badges, no numbered circles, no emoji, no icon sets.

## Pictures

Stills from our clay film: Umm Hamad at her stall at night (home), the stall and its lantern thread (shop, beside "Silah connects you with the seller"), the box with the green sticker (order page). One picture a screen at most, each captioned as a still from our clay film and never as the seller. WebP, two widths, `width` and `height` set, lazy-loaded below the first screen.

## Motion

Almost none. The selected product's check steps in on twos (12 frames a second, the brand rhythm); nothing loops. With `prefers-reduced-motion`, nothing moves.

## Weight

Under 600 KB a page on first load for a cheap Android phone on 4G. The listen audio and the voice note load only when played.

## Checks

`tests/web/test_design.py` opens every page at 390 x 844 and 1440 x 900, saves the screenshots to `var/screens/design/`, checks no sideways scroll, tap targets, picture sizes and page weight, and on macOS compares each screenshot with the reference in `tests/web/screens/`.
