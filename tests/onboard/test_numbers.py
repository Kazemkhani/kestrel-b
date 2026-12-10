"""onboard/numbers.py: the only place a price value is made, from the seller's own words.

The language model never produces a number (pack 06 section 7, fence 7). It
only points at the words; this code reads the value from them, or gives none.
"""

import pytest

from onboard import numbers


@pytest.mark.parametrize(
    "quote,value",
    [
        ("بخمسة وثلاثين درهم", 35.0),
        ("بعشرين درهم", 20.0),
        ("35 درهم", 35.0),
        ("٣٥ درهم", 35.0),
        ("بخمستعش", 15.0),
        ("خمسة عشر درهماً", 15.0),
        ("بميه وخمسين", 150.0),
        ("ثلاث مية درهم", 300.0),
        ("بعشرة دراهم", 10.0),
        ("بعشرين ونص", 20.5),
        ("12.5 درهم", 12.5),
        ("العلبة كيلو بخمسة وثلاثين درهم", 35.0),
    ],
)
def test_one_number_in_the_words_gives_its_value(quote, value):
    assert numbers.price_value(quote) == (value, None)


@pytest.mark.parametrize(
    "quote,why",
    [
        ("والسعر نتفق عليه", "no number"),
        ("بخمسة أو ستة دراهم", "more than one number"),
        ("", "no number"),
        (None, "no number"),
    ],
)
def test_no_number_or_two_numbers_gives_no_value(quote, why):
    value, reason = numbers.price_value(quote)
    assert value is None
    assert why in reason


def test_quote_must_appear_in_the_transcript_ignoring_marks_and_spacing():
    transcript = "عندنا تمر خلاص، العلبة كيلو بخمسةٍ  وثلاثين درهم."
    assert numbers.in_transcript("بخمسة وثلاثين درهم", transcript)
    assert numbers.in_transcript("العلبة كيلو", transcript)
    assert not numbers.in_transcript("بأربعين درهم", transcript)
    assert not numbers.in_transcript("", transcript)
    assert not numbers.in_transcript(None, transcript)


def test_numbers_in_arabic_text_finds_words_and_digits():
    text = "العلبة كيلو بخمسة وثلاثين درهم، والقارورة بعشرين، وعندنا ٣ أنواع"
    assert numbers.numbers_in_arabic(text) == {35.0, 20.0, 3.0}


def test_digits_in_any_script_are_read():
    assert numbers.digits_in("35 AED, ३५, ൩൫, ۳۵, 20.5") == {35.0, 20.5}
    assert numbers.digits_in("no digits here") == set()


def test_a_translation_may_only_repeat_numbers_the_source_holds():
    source = "العلبة كيلو بخمسة وثلاثين درهم"
    assert numbers.adds_no_number(source, "A one-kilo box for 35 dirhams")
    assert numbers.adds_no_number(source, "A box of one kilo for thirty-five dirhams")
    assert not numbers.adds_no_number(source, "A 1 kg box for 35 dirhams")
    assert not numbers.adds_no_number(source, "A box for 40 dirhams")


def test_a_joined_and_or_for_before_a_word_still_matches():
    transcript = "واللقيمات نسويها على الطلب"
    assert numbers.in_transcript("اللقيمات", transcript)
    assert not numbers.in_transcript("لقيمات حلوة", transcript)
