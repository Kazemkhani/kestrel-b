"""What may stand on a wall in front of a hall (server/stage.py). It fails closed: what it cannot be sure of, it hides.

Of all she says on the call, only three things may leave the server for the screen: the words the agent pointed at as a
product's name, its unit and its price, and only where they stand in her words. Everything between and around them stays
here: she agreed to show what she sells and for how much, not who she lives with. A gap is shown as "…".

hide() blanks anything that could be a telephone number in what is left. onboard.pipeline._mask_phones does the same for
her draft and is weaker on purpose: a seller who says "five, ten, twenty, thirty" is giving prices, and her draft must
keep them. web/shop/call.js holds the same rule again, as a second lock; tests/web/test_stage.py holds the two together.
"""

from __future__ import annotations

import re

from onboard import numbers

HIDDEN = "•••"
GAP = "…"
PHONE_DIGITS = 7  # as many digits as this, said close together in any form, are a telephone number
WORDS = 10  # the longest phrase of hers on the wall
NAME_WORDS, UNIT_WORDS = 6, 4
TRANSLATED_CHARS = 80  # a longer translation of a short name or unit is not one: it is left out
MAX_PRICE_DIGITS = 5

ZERO = {"صفر", "زيرو", "اصفار", "zero", "oh", "nought"}
ENGLISH = {w: n for n, words in {
    1: "one two three four five six seven eight nine",
    2: "ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty "
       "seventy eighty ninety",
    3: "hundred"}.items() for w in words.split()}
AGAIN = {"مرتين": 1, "دبل": 1, "double": 1, "triple": 2}  # "five twice": one more digit
MORE_DIGITS = {"ثنتان": 1, "ثنتي": 1, "اثنا": 1, "اثني": 1, "ثلاثا": 1, "ثمانيه": 1}  # forms numbers.py does not read as a price
MONEY = {"درهم", "دراهم", "درهما", "dirham", "dirhams", "aed"}
SIZES = numbers.SIZES | {"جرام", "غرام", "حبه", "حبات", "قطعه", "kg", "g", "kilo", "ml"}
HER_NUMBER = {"رقمي", "رقم", "جوالي", "تلفوني", "هاتفي", "موبايلي", "نمرتي", "واتسابي"}  # "my number is": all of it goes
SELLING = {"عندنا", "عندي", "عندج", "لدي", "لدينا", "ابيع", "نبيع", "بيع", "اسوي", "نسوي", "فيه", "وفي", "معي", "معنا"}
_SENTENCE_END = re.compile(r"[.!?؟۔]\W*$")


def _bare(word: str, known) -> str | None:
    """The word without a joined "and", "for" or "the", if that is one of `known`."""
    return next((word[len(p):] for p in ("", "و", "ب", "وب", "ف", "ال", "وال", "بال") if word.startswith(p) and word[len(p):] in known), None)


def _said(word: str) -> tuple[str, int, bool] | None:
    """(kind, how many digits, joined by "and") for a word that names a number."""
    low = word.lower()
    if _bare(low, ZERO):
        return "zero", 1, False
    if low in ENGLISH:
        return "english", ENGLISH[low], False
    if (bare := _bare(low, MORE_DIGITS)) is not None:
        return "unit", MORE_DIGITS[bare], low != bare
    joined, hit = numbers._token(word)
    if hit is None or hit[0] == "fraction":
        return None
    return hit[0], len(str(int(hit[1]))), joined


def _digits_of(run: list[tuple]) -> int:
    """How many digits a run of number words spells. "خمسة وأربعين" is 45: two digits, not three."""
    total = size = last = 0
    kind = ""
    for k, n, joined in run:
        if k == "ten" and kind == "unit" and not joined:
            size = 2
        elif k == "hundred" and kind == "unit" and not joined:
            size = 3
        elif k in ("thousand", "thousands") and size and size <= 3 and not joined and kind != "digits":
            size += 3
        elif joined and (n < last and last >= 3 or kind == "unit" and n == 2):
            size = max(size, n)
        else:
            total, size = total + size, n
        kind, last = k, n
    return total + size


def hide(text: str | None) -> str | None:
    """The text with anything like a telephone number blanked: digits of any script and number words of any kind (units,
    teens, tens, hundreds, English) counted together, with up to two other words between them, and everything from "my
    number" to the end of that sentence."""
    if not text:
        return None
    shown = text.split()
    words = [numbers.normalise(w).split() for w in shown]
    gone: set[int] = set()
    cut = False
    for i, parts in enumerate(words):
        cut = cut or any(_bare(p, HER_NUMBER) for p in parts)
        if cut:
            gone.add(i)
            cut = not _SENTENCE_END.search(shown[i])
    run: list[tuple] = []
    at: list[int] = []
    gap = 0

    def close() -> None:
        if _digits_of(run) >= PHONE_DIGITS:
            gone.update(range(at[0], at[-1] + 1))
        run.clear()
        at.clear()

    for i, parts in enumerate(words):
        found = False
        for p in parts:
            digits = len(re.findall(r"\d", p))
            hit = ("digits", digits, False) if digits else _said(p)
            if hit is None and run and p.lower() in AGAIN:
                hit = ("digits", AGAIN[p.lower()], False)
            if hit:
                run.append(hit)
                found = True
        if found:
            at.append(i)
            gap = 0
            continue
        if not run or not parts or parts == ["و"]:
            continue
        gap += 1
        if gap > 2 or any(_bare(p.lower(), SIZES | MONEY) for p in parts):
            close()
    close()
    out: list[str] = []
    for i, w in enumerate(shown):
        if i not in gone:
            out.append(w)
        elif not out or out[-1] != HIDDEN:
            out.append(HIDDEN)
    return " ".join(out)


def _trim(text: str) -> str:
    return re.sub(r"^\W+|[\s،,.؛;:]+$", "", text)


def _cut(quote: str | None, most: int) -> str | None:
    """Numbers are hidden first: a telephone number cut short no longer looks like one, and its start would show."""
    parts = _trim(hide(quote) or "").split()
    return " ".join(parts[:most]) + (GAP if len(parts) > most else "") or None


def name(quote: str | None) -> str | None:
    """A product's name as she said it, cut to a length a tag can hold."""
    return _cut(quote, NAME_WORDS)


def unit(quote: str | None) -> str | None:
    """What it is sold by, cut the same way."""
    return _cut(quote, UNIT_WORDS)


def price(quote: str | None) -> str | None:
    """Of the words the agent quoted as the price, the number itself and "dirhams". None if they hold no one number, or
    one too long to be a price."""
    shown = (quote or "").split()
    words = [(p, i) for i, w in enumerate(shown) for p in numbers.normalise(w).split()]
    spans = numbers._spans([p for p, _ in words])
    if len(spans) != 1 or spans[0][2] != spans[0][2] or len(str(int(spans[0][2]))) > MAX_PRICE_DIGITS:
        return None
    first, after, _ = spans[0]
    if first and words[first - 1][0] in ("ب", "وب"):  # "for 35", written apart by normalise()
        first -= 1
    if after < len(words) and words[after][0] in MONEY:
        after += 1
    return _trim(" ".join(shown[words[first][1]: words[after - 1][1] + 1]))


def phrase(words_ar: str, product: dict) -> list[list] | None:
    """What she said about one product, for the wall: [[text, whether these are the price words], ...]. The price first,
    then the nearest mention of the name before it (she may have said the name again to correct a price). Up to two words
    of selling before the name, and between name and price only the unit; everything else is "…". None: not in her words."""
    shown = words_ar.split()
    flat = [(p, i) for i, w in enumerate(shown) for p in numbers.normalise(w).split()]
    t = [p for p, _ in flat]
    name_q = numbers.normalise(product.get("name_quote")).split()
    price_q = numbers.normalise(price(product.get("price_quote"))).split()
    names = numbers._matches(name_q, t) if name_q else []
    if not names:
        return None
    heard = {(s, e) for s, e, _ in numbers._spans(t)}
    prices = [k for k in (numbers._matches(price_q, t) if price_q else [])
              if all((k + s, k + e) in heard for s, e, _ in numbers._spans(price_q))]  # never "thirty" out of "thirty-five"
    pairs = [(p - n - len(name_q), n, p) for n in names for p in prices if p >= n + len(name_q)]
    if pairs:
        _, n, p = min(pairs)
    elif prices:  # the price came first: "for twenty, the syrup"
        p, n = min(((p, n) for p in prices for n in names), key=lambda x: abs(x[1] - x[0]))
    else:
        n, p = names[-1], None

    def text(a: int, b: int) -> list[str]:
        """The words as she said them, from place a up to b of the normalised words."""
        out: list[str] = []
        for i in dict.fromkeys(i for _, i in flat[a:b]):
            out.append(shown[i])
        return out

    called = (hide(" ".join(text(n, n + len(name_q)))) or "").split()  # before the cut, as in _cut()
    most = min(NAME_WORDS, max(1, WORDS - (len(price_q) if p is not None else 0)))
    if len(called) > most:
        called = [*called[:most], GAP]
    lead: list[str] = []
    for k in range(n - 1, max(-1, n - 3), -1):
        if not _bare(t[k], SELLING) or _SENTENCE_END.search(shown[flat[k][1]]):
            break
        lead.insert(0, shown[flat[k][1]])
    if p is None:
        return _clean([[" ".join([*lead, *called]), False]])
    cost = text(p, p + len(price_q))
    a, b = (n + len(name_q), p) if n < p else (p + len(price_q), n)
    unit = set(numbers.normalise(product.get("unit_quote")).split())
    between: list[str] = []
    for k in range(a, b):
        w = shown[flat[k][1]]
        if t[k] in unit or _bare(t[k], unit):
            if not between or between[-1] != w:
                between.append(w)
        elif t[k] not in ("و", "ب") and (not between or between[-1] != GAP):
            between.append(GAP)
    said = [w for w in between if w != GAP]
    if len(said) > UNIT_WORDS or len([w for w in called if w != GAP]) + len(said) + len(cost) > WORDS:
        between = [GAP]
    if len(lead) + len([w for w in [*called, *between] if w != GAP]) + len(cost) > WORDS:
        lead = []
    if n < p:
        if called[-1] == GAP and between[:1] == [GAP]:
            called.pop()
        return _clean([[" ".join([*lead, *called, *between]), False], [" ".join(cost), True]])
    return _clean([[" ".join(cost), True], [" ".join([*between, *called]), False]])


def _clean(parts: list[list]) -> list[list]:
    parts[-1][0] = _trim(parts[-1][0]) or parts[-1][0]
    return [[hide(text), is_price] for text, is_price in parts if text]
