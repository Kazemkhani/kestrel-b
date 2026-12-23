"""Every whole price from 1 to 9,999, said the way people say it, is read exactly or not at all."""
from __future__ import annotations

import pytest
from hypothesis import example, given, settings, strategies as st

from onboard import numbers

ONES = ["", "واحد", "اثنين", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة"]
TEENS = ["عشرة", "احدعش", "اثنعش", "ثلاثة عشر", "أربعة عشر", "خمسة عشر", "ستة عشر", "سبعة عشر", "ثمانية عشر", "تسعة عشر"]
TENS = ["", "", "عشرين", "ثلاثين", "أربعين", "خمسين", "ستين", "سبعين", "ثمانين", "تسعين"]
HUNDREDS = ["", "مية", "ميتين", "ثلاث مية", "أربع مية", "خمس مية", "ست مية", "سبع مية", "ثمان مية", "تسع مية"]
THOUSANDS = ["", "ألف", "ألفين", "ثلاثة آلاف", "أربعة آلاف", "خمسة آلاف", "ستة آلاف", "سبعة آلاف", "ثمانية آلاف", "تسعة آلاف"]


def say(n: int) -> str:
    parts = [THOUSANDS[n // 1000], HUNDREDS[n % 1000 // 100]]
    r = n % 100
    if r < 10:
        parts.append(ONES[r])
    elif r < 20:
        parts.append(TEENS[r - 10])
    else:
        parts += [ONES[r % 10], TENS[r // 10]]
    return " و".join(p for p in parts if p)


def heard(words: str):
    return numbers.price_in_transcript(words + " درهم", "أبيع العسل ب" + words + " درهم والتوصيل علينا")[0]


@settings(max_examples=3000, deadline=None)
@given(st.integers(1, 999))
def test_prices_under_a_thousand_are_read_exactly_or_not_at_all(n):
    assert heard(say(n)) in (float(n), None)


@settings(max_examples=3000, deadline=None)
@given(st.integers(1000, 9999))
@example(1300)
@example(3000)
def test_prices_over_a_thousand_are_read_exactly_or_not_at_all(n):
    """Catches: "three thousand" read as 3 dirhams, "one thousand three hundred" read as 100,300."""
    assert heard(say(n)) in (float(n), None), (say(n), heard(say(n)))


@pytest.mark.parametrize("words,value", [("1,250", 1250.0), ("١٬٢٥٠", 1250.0), ("1250", 1250.0), ("٣٥٫٥", 35.5), ("35.5", 35.5)])
def test_thousands_separators(words, value):
    """Catches: "1,250 dirhams" read as 1.25 dirhams."""
    got = numbers.price_in_transcript(words + " درهم", "العسل السعر " + words + " درهم")[0]
    assert got in (value, None), got


@pytest.mark.parametrize("words", ["ب35 درهم", "بـ35 درهم", "ب٣٥ درهم"])
def test_a_price_written_with_a_joined_b_is_heard(words):
    """Catches: "ب35 درهم", the usual way a transcript writes "for 35 dirhams", is never read, so she is asked again."""
    assert numbers.price_in_transcript(words, "الكيلو " + words)[0] == 35.0


@pytest.mark.parametrize("words,value", [("خمسة وربع", 5.25), ("عشرين إلا ربع", 19.75), ("خمسة ونص", 5.5)])
def test_quarters_are_read_or_asked_never_dropped(words, value):
    assert heard(words) in (value, None), heard(words)


@pytest.mark.parametrize("words,first,second", [
    ("الكيلو بعشرين ونص الكيلو بعشرة دراهم", 20.0, 10.0),
    ("الكيلو بعشرين وربع كيلو بستة دراهم", 20.0, 6.0),
    ("الكيلو بخمسة وعشرين ونص درهم", 25.5, None),
])
def test_half_a_kilo_after_a_price_is_a_size_and_never_part_of_it(words, first, second):
    """Catches: "a kilo for twenty, and half a kilo for ten" read as 20.50."""
    assert [v for _s, _e, v in numbers._spans(numbers.normalise(words).split())] == [v for v in (first, second) if v]


def test_a_third_is_asked_never_rounded():
    assert heard("خمسة وثلث") is None and numbers.price_value("خمسة وثلث")[0] is None


@pytest.mark.parametrize("words,value", [("ثلاثة آلاف", 3000.0), ("ألف وثلاث مية", 1300.0), ("خمسة وعشرين ألف", 25000.0),
                                         ("ثلاثة آلاف وخمس مية وعشرين", 3520.0), ("ألفين وخمسمية", 2500.0)])
def test_thousands_as_people_say_them(words, value):
    assert heard(words) == value
