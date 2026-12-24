"""Numbers from the seller's own words. The only place a price value is made.

A language model never produces a number (pack 06-LANES.md section 7, fence
7). In voice to shop the model only points at the seller's words (a quote
copied from the transcript); this module checks that the quote really is in
the transcript and reads the value from it, or gives no value with a reason.

Arabic price words are read in Modern Standard and Gulf forms ("خمسة
وثلاثين", "خمستعش", "ميه وخمسين", "عشرين ونص") and digits in any script. A
quote with no number, or with more than one, gives no value: the teammate
asks the seller at the read-back.
"""

from __future__ import annotations

import re
import unicodedata

# Arabic marks that do not change a word: short vowels, shadda, sukun, tanwin,
# the dagger alif and the tatweel.
_MARKS = re.compile("[ً-ْٰـ]")
_PUNCT = re.compile(r"[،؛؟۔,;:!?\"'«»()\[\]{}\-–/]+|\.(?!\d)|(?<!\d)\.")
_DIGITS = re.compile(r"\d+(?:\.\d+)?")

UNITS = {
    "واحد": 1, "وحده": 1, "اثنين": 2, "اثنان": 2, "اثنتين": 2, "ثنتين": 2, "ثنين": 2,
    "ثلاث": 3, "ثلاثه": 3, "تلات": 3, "تلاته": 3, "اربع": 4, "اربعه": 4, "خمس": 5, "خمسه": 5,
    "ست": 6, "سته": 6, "سبع": 7, "سبعه": 7, "ثمان": 8, "ثماني": 8, "ثمانيه": 8, "ثمنيه": 8,
    "تسع": 9, "تسعه": 9,
}  # fmt: skip
TEN = {"عشر": 10, "عشره": 10}
TENS = {
    "عشرين": 20, "عشرون": 20, "ثلاثين": 30, "ثلاثون": 30, "تلاتين": 30, "اربعين": 40, "اربعون": 40,
    "خمسين": 50, "خمسون": 50, "ستين": 60, "ستون": 60, "سبعين": 70, "سبعون": 70,
    "ثمانين": 80, "ثمانون": 80, "تسعين": 90, "تسعون": 90,
}  # fmt: skip
HUNDRED_WORDS = ("ميه", "مايه", "مئه", "مائه", "ميت")
HUNDREDS = {"ميتين": 200, "مئتين": 200, "مائتين": 200, "مئتان": 200, "مائتان": 200}
THOUSANDS = {"الف": 1000, "الفين": 2000, "الفان": 2000}
THOUSANDS_OF = "الاف"  # only after a number: ثلاثه الاف
# Joined to a price ("خمسة وربع") they are part of it. A third has no exact value, so she is asked.
FRACTIONS = {"نص": 0.5, "نصف": 0.5, "ربع": 0.25, "ثلث": float("nan")}
LESS = "الا"  # عشرين الا ربع: 19.75
# "Twenty, and half a kilo for ten": a fraction with one of these after it is a size, never part of the price before.
SIZES = {"كيلو", "كيلوغرام", "كيلوجرام", "كجم", "كغ", "لتر", "ليتر", "درزن", "دزينه", "علبه", "كرتون", "صندوق", "كيس"}
TEEN_SUFFIXES = ("طعش", "تعش", "طاعش", "طاش", "عش")
SPECIAL_TEENS = {"احدعش": 11, "حداش": 11, "حدعش": 11, "حداعش": 11, "اثنعش": 12, "ثنعش": 12, "اطنعش": 12, "اثناعش": 12, "سطعش": 16, "ستعش": 16}
TEEN_STEMS = {"ثلث": 3, "ثل": 3, "تل": 3, "ثمن": 8, "تمن": 8}  # short stems used only before "طعش": ثلثطعش is 13, though ثلث alone is a third
PREFIXES = ("وب", "و", "ب", "ف")
# Formal eleven and twelve (إحدى عشر, اثنا عشر). Read only before عشر or عشرة: alone, احد means "anyone".
TEEN_UNITS = {"احد": 1, "احدي": 1, "اثنا": 2, "اثني": 2, "اثنتا": 2, "اثنتي": 2}
# A half or a quarter of a hundred or a thousand: نص مية is 50, ربع مية is 25.
SCALES = {**{word: 100 for word in HUNDRED_WORDS}, "الف": 1000}
# A hundredth of a dirham. A number said in fils is asked again, never read as dirhams.
FILS = {"فلس", "فلسا"}
CLITICS = ("و", "ب", "ف", "ل", "وب", "ول", "فب")


# Digits said one by one, as in a phone number ("صفر خمسة صفر ..."), in normalised form.
DIGIT_WORDS = {
    "صفر": 0, "واحد": 1, "وحده": 1, "اثنين": 2, "اثنان": 2, "ثنين": 2, "ثلاث": 3, "ثلاثه": 3, "تلاته": 3,
    "اربع": 4, "اربعه": 4, "خمس": 5, "خمسه": 5, "ست": 6, "سته": 6, "سبع": 7, "سبعه": 7,
    "ثمان": 8, "ثمانيه": 8, "ثمنيه": 8, "تسع": 9, "تسعه": 9,
}  # fmt: skip


def is_digit_word(word: str) -> bool:
    """A word that names one digit, with or without a joined "and" (و)."""
    w = normalise(word)
    return w in DIGIT_WORDS or (w.startswith("و") and w[1:] in DIGIT_WORDS)


def normalise(text: str | None) -> str:
    """Arabic text reduced for matching: no marks or punctuation, one alef, one ya,
    ta marbuta as ha, digits of every script as ASCII, single spaces."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = _MARKS.sub("", text)
    text = re.sub("[أإآٱ]", "ا", text)  # alef forms
    text = text.replace("ى", "ي").replace("ة", "ه")  # alef maqsura, ta marbuta
    text = "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c for c in text)
    text = re.sub(r"(?<![\d.,])[1-9]\d{0,2}(?:[,٬]\d{3})+(?![\d.,]\d|\d)", lambda m: re.sub("[,٬]", "", m.group()), text)  # 1,250
    text = re.sub(r"(?<=\d)[٫,](?=\d)", ".", text)  # decimal separator
    text = re.sub(r"(?<!\w)(وب|[وبفل])(?=\d)", r"\1 ", text)  # "for 35" written as one word: ب35
    text = _PUNCT.sub(" ", text)
    return " ".join(text.split())


def in_transcript(quote: str | None, transcript: str | None) -> bool:
    """True if the quote, normalised, is a run of whole words of the transcript."""
    q, t = normalise(quote).split(), normalise(transcript).split()
    return bool(q and t and _matches(q, t))


def _word_value(word: str) -> tuple[str, float] | None:
    """(kind, value) for one number word, kind in unit, ten, tens, hundred, thousand, thousands, fraction."""
    if word in UNITS:
        return "unit", UNITS[word]
    if word in TEN:
        return "ten", 10
    if word in TENS:
        return "tens", TENS[word]
    if word in SPECIAL_TEENS:
        return "tens", SPECIAL_TEENS[word]
    if word in HUNDREDS:
        return "tens", HUNDREDS[word]
    if word in HUNDRED_WORDS:
        return "hundred", 100
    if word in THOUSANDS:
        return "thousand", THOUSANDS[word]
    if word == THOUSANDS_OF:
        return "thousands", 1000
    if word in FRACTIONS:
        return "fraction", FRACTIONS[word]
    for suffix in TEEN_SUFFIXES:  # Gulf teens written as one word: خمستعش, سبعطعش
        stem = word[: -len(suffix)] if word.endswith(suffix) else None
        if stem in TEEN_STEMS:
            return "tens", 10 + TEEN_STEMS[stem]
        if stem:
            for unit_word, unit in UNITS.items():
                if stem in (unit_word, unit_word.rstrip("ه")):
                    return "tens", 10 + unit
    for hundred in HUNDRED_WORDS:  # ثلاثمية, خمسميه
        if word.endswith(hundred) and word[: -len(hundred)] in UNITS:
            return "tens", UNITS[word[: -len(hundred)]] * 100
    return None


def _token(word: str) -> tuple[bool, tuple[str, float] | None]:
    """(joined by "and", value) for a word, trying it bare and then without a prefix."""
    hit = _word_value(word)
    if hit:
        return False, hit
    for prefix in PREFIXES:
        if word.startswith(prefix) and len(word) > len(prefix) + 1:
            hit = _word_value(word[len(prefix) :])
            if hit:
                return prefix.startswith("و"), hit
    return False, None


def _teen_unit(word: str, following: str) -> tuple[bool, tuple[str, float]] | None:
    """(joined by "and", the unit) for the first word of a formal eleven or twelve, only when عشر follows."""
    if following not in TEN:
        return None
    for prefix in ("",) + PREFIXES:
        if word.startswith(prefix) and word[len(prefix):] in TEEN_UNITS:
            return prefix.startswith("و"), ("unit", TEEN_UNITS[word[len(prefix):]])
    return None


def _spans(words: list[str]) -> list[tuple[int, int, float]]:
    """Every number in a list of normalised words as (first word, word after the last, value).

    Expressions are maximal: words joined by "and" (و), teens, hundreds and a
    joined half or quarter belong to one expression, so "بخمسة وثلاثين" is one span worth 35."""
    found: list[tuple[int, int, float]] = []
    start, current, last_kind = -1, None, ""
    added = 0.0  # the last word's own value: in "الف وثلاث ميه" the hundred multiplies the three, not the thousand

    def close(end: int) -> None:
        nonlocal start, current, last_kind
        if current is not None:
            found.append((start, end, current))
        start, current, last_kind = -1, None, ""

    skip = False
    for i, word in enumerate(words):
        if skip:  # the hundred of "نص مية", already read
            skip = False
            continue
        if _DIGITS.fullmatch(word):
            close(i)
            found.append((i, i + 1, float(word)))
            continue
        following = words[i + 1] if i + 1 < len(words) else ""
        if word == LESS and current is not None and following in FRACTIONS:
            current -= FRACTIONS[following]
            close(i + 2)
            continue
        joined, hit = _teen_unit(word, following) or _token(word)
        if hit is None:
            close(i)
            continue
        kind, value = hit
        if kind == "fraction":
            if current is not None and joined and following.removeprefix("ال") not in SIZES:
                current += value
                close(i + 1)
            elif current is None and following in SCALES:  # نص مية: half of a hundred, one number
                start, current, last_kind, added = i, value * SCALES[following], "tens", value * SCALES[following]
                skip = True
            else:
                close(i)  # a bare "half" is a size (half a kilo), not a price
            continue
        if kind == "thousands":
            if current is None or joined or current >= 1000:
                close(i)
                continue
            kind = "thousand"
        if current is None:
            start, current, last_kind = i, float(value), kind
        elif kind == "ten" and last_kind == "unit" and not joined:
            current += 10  # خمسة عشر
            last_kind = "tens"
        elif kind == "hundred" and last_kind == "unit" and not joined:
            current += added * 99  # ثلاث مية, also after a thousand
            last_kind = "tens"
        elif kind == "thousand" and value == 1000 and not joined and current < 1000:
            current *= 1000
            last_kind = "thousand"
        elif joined:
            current += value
            last_kind = kind
        else:
            close(i)
            start, current, last_kind = i, float(value), kind
        added = float(value)
    close(len(words))
    return found


def _expressions(text: str) -> list[float]:
    """Every number written in the text, in order: digit runs and Arabic number words."""
    return [value for _s, _e, value in _spans(normalise(text).split())]


def _is_number_word(word: str) -> bool:
    if _DIGITS.fullmatch(word):
        return True
    _joined, hit = _token(word)
    return hit is not None and hit[0] not in ("fraction", "thousands")


def _matches(q: list[str], t: list[str]) -> list[int]:
    """Every word position where the quote's words stand in the transcript (a joined
    "and", "with", "so" or "for" may precede any word)."""

    def same(heard: str, quoted: str) -> bool:
        return heard == quoted or any(heard == p + quoted for p in CLITICS)

    return [i for i in range(len(t) - len(q) + 1) if all(same(t[i + k], w) for k, w in enumerate(q))]


def price_in_transcript(quote: str | None, transcript: str | None) -> tuple[float | None, str | None]:
    """The price the seller said, or (None, reason). The only way a price is made.

    The quote must stand in the transcript and cover exactly one whole number
    expression of it: nothing cut off ("ثلاثين" out of "خمسة وثلاثين"), no number
    word directly before or after, and the value read from the quote must equal
    the value of that whole expression in the transcript."""
    q, t = normalise(quote).split(), normalise(transcript).split()
    if not q:
        return None, "the seller did not say a price: ask her"
    quoted = _spans(q)
    if not quoted:
        return None, "no number in the seller's words: ask the seller"
    if _in_fils(q, quoted):
        return None, FILS_REASON
    if len({v for _s, _e, v in quoted}) > 1:
        return None, "more than one number in the seller's words: ask the seller"
    if len(quoted) > 1:
        return None, "the number is said twice in the quoted words: ask the seller"
    qs, qe, value = quoted[0]
    positions = _matches(q, t)
    if not positions:
        return None, "the price words are not in the transcript: ask the seller"
    heard = {(s, e): v for s, e, v in _spans(t)}
    for i in positions:
        whole = heard.get((i + qs, i + qe))
        before = t[i + qs - 1] if i + qs > 0 else ""
        after = t[i + qe] if i + qe < len(t) else ""
        if whole == value and not _is_number_word(before) and not _is_number_word(after):
            return (None, FILS_REASON) if after in FILS else (value, None)
    return None, "the quote is only part of a number the seller said: ask the seller"


FILS_REASON = "the price is in fils: ask the seller for the price in dirhams"


def _in_fils(words: list[str], spans: list[tuple[int, int, float]]) -> bool:
    """True if a number in these words is followed by "fils"."""
    return any(end < len(words) and words[end] in FILS for _start, end, _value in spans)


def price_value(quote: str | None) -> tuple[float | None, str | None]:
    """(value, None) if the seller's words hold exactly one number, else (None, reason)."""
    words = normalise(quote or "").split()
    spans = _spans(words)
    values = [value for _s, _e, value in spans]
    if spans and _in_fils(words, spans):
        return None, FILS_REASON
    if not values:
        return None, "no number in the seller's words: ask the seller"
    if len(set(values)) > 1 or values[0] != values[0]:  # a third: no exact value
        return None, "more than one number in the seller's words: ask the seller"
    return values[0], None


def numbers_in_arabic(text: str | None) -> set[float]:
    return set(_expressions(text or ""))


def digits_in(text: str | None) -> set[float]:
    """Numbers written with digits of any script (Latin, Arabic-Indic, Devanagari, Malayalam...)."""
    if not text:
        return set()
    plain = "".join(str(unicodedata.digit(c)) if unicodedata.digit(c, None) is not None else c for c in text)
    plain = re.sub(r"(?<=\d),(?=\d{3}\b)", "", plain)
    return {float(m) for m in _DIGITS.findall(plain)}


def adds_no_number(source_ar: str | None, translation: str | None) -> bool:
    """True if every digit-written number in the translation is a number the Arabic source holds."""
    return digits_in(translation) <= numbers_in_arabic(source_ar)
