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
HALF = {"نص", "نصف"}
TEEN_SUFFIXES = ("طعش", "تعش", "طاعش", "عش")
SPECIAL_TEENS = {"احدعش": 11, "حداش": 11, "حدعش": 11, "اثنعش": 12, "اطنعش": 12, "سطعش": 16, "ستعش": 16}
PREFIXES = ("وب", "و", "ب", "ف")
CLITICS = ("و", "ب", "ف", "ل", "وب", "ول", "فب")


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
    text = re.sub(r"(?<=\d)[٫,](?=\d)", ".", text)  # decimal separator
    text = _PUNCT.sub(" ", text)
    return " ".join(text.split())


def in_transcript(quote: str | None, transcript: str | None) -> bool:
    """True if the quote, normalised, is a non-empty run of whole words of the transcript."""
    q, t = normalise(quote).split(), normalise(transcript).split()
    if not q or not t:
        return False

    def same(heard: str, quoted: str) -> bool:  # a joined "and", "with", "so" or "for" may precede a word
        return heard == quoted or any(heard == p + quoted for p in CLITICS)

    return any(all(same(t[i + k], w) for k, w in enumerate(q)) for i in range(len(t) - len(q) + 1))


def _word_value(word: str) -> tuple[str, float] | None:
    """(kind, value) for one number word, kind in unit, ten, tens, hundred, thousand, half."""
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
    if word in HALF:
        return "half", 0.5
    for suffix in TEEN_SUFFIXES:  # Gulf teens written as one word: خمستعش, سبعطعش
        stem = word[: -len(suffix)] if word.endswith(suffix) else None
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


def _expressions(text: str) -> list[float]:
    """Every number written in the text, in order: digit runs and Arabic number words."""
    found: list[float] = []
    current: float | None = None
    last_kind = ""

    def close():
        nonlocal current, last_kind
        if current is not None:
            found.append(current)
        current, last_kind = None, ""

    for word in normalise(text).split():
        if _DIGITS.fullmatch(word):
            close()
            found.append(float(word))
            continue
        joined, hit = _token(word)
        if hit is None:
            close()
            continue
        kind, value = hit
        if kind == "half":
            if current is not None and joined:
                current += 0.5
                close()
            continue  # a bare "half" is a size (half a kilo), not a price
        if current is None:
            current, last_kind = float(value), kind
        elif kind == "ten" and last_kind == "unit" and not joined:
            current += 10  # خمسة عشر
            last_kind = "tens"
        elif kind == "hundred" and last_kind == "unit" and not joined:
            current *= 100  # ثلاث مية
            last_kind = "tens"
        elif kind == "thousand" and not joined:
            current *= 1000
            last_kind = "tens"
        elif joined:
            current += value
            last_kind = kind
        else:
            close()
            current, last_kind = float(value), kind
    close()
    return found


def price_value(quote: str | None) -> tuple[float | None, str | None]:
    """(value, None) if the seller's words hold exactly one number, else (None, reason)."""
    values = _expressions(quote or "")
    if not values:
        return None, "no number in the seller's words: ask the seller"
    if len(set(values)) > 1:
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
