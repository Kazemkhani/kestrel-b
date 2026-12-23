"""What may stand on a wall in front of a hall (server/wall.py): no telephone number in any form, and nothing of her life."""

import json
from pathlib import Path

import pytest

from server import wall

# Every form an attacker got past the first mask on 23 December 2026, and the plain ones. None is a real number.
NUMBERS = {
    "spaced": "040 123 4567", "arabic digits": "٠٤٠ ١٢٣ ٤٥٦٧", "arabic commas": "040، 123، 4567", "dots": "040...123...4567",
    "and between": "040 و 123 و 4567", "and then": "040 وبعدها 123 وبعدها 4567",
    "one by one": "صفر خمسة صفر واحد اثنين ثلاثة أربعة خمسة ستة سبعة",
    "feminine": "صفر خمس صفر واحد ثنتين ثلاث اربع خمس ست سبع",
    "in tens": "صفر خمسين ثلاثة وعشرين خمسة وأربعين سبعة وستين تسعة وثمانين",
    "in tens with commas": "صفر خمسين، ثلاثة وعشرين، خمسة وأربعين، سبعة وستين",
    "with a hundred": "صفر خمسين مية وثلاثة وعشرين خمسة وأربعين سبعة وستين",
    "with a teen": "صفر خمسين اثنا عشر أربعة وثلاثين خمسة وستين سبعة", "gulf teens": "صفر خمسين خمستعش سبعطعش عشرين",
    "fillers": "صفر خمسة صفر، يعني، واحد اثنين ثلاثة، بعدين أربعة خمسة ستة سبعة",
    "zero in English": "زيرو خمسة زيرو واحد اثنين ثلاثة أربعة", "English": "zero five zero one two three four five six seven",
    "English in tens": "oh fifty twenty three forty five sixty seven", "mixed": "صفر خمسين 123 45 67",
    "said twice": "صفر خمسة صفر واحد واحد ثلاثة خمسة مرتين ستة",
}
PLAIN = ["بخمسة وثلاثين درهم", "ألف وخمسمية وخمسة وعشرين درهم", "خمسين ألف درهم", "ثلاث مية وخمسين", "تمر خلاص 1000 جرام",
         "علبة 24 حبة 500 جرام", "Khalas dates 2027", "ودبس تمر، القارورة", "12.5"]


@pytest.mark.parametrize("form", NUMBERS)
def test_a_telephone_number_is_hidden_in_every_form(form):
    shown = wall.hide(f"خلاص {NUMBERS[form]} تمر")
    assert shown in ("خلاص ••• تمر", "خلاص •••"), shown


def test_everything_from_my_number_to_the_end_of_that_sentence_goes():
    assert wall.hide("خلاص رقمي صفر خمسة عند بيتي. ودبس") == "خلاص ••• ودبس"
    assert wall.hide("تمر وجوالي عند ولدي") == "تمر •••"


@pytest.mark.parametrize("text", PLAIN)
def test_prices_sizes_and_names_are_left_alone(text):
    assert wall.hide(text) == text


def test_a_list_of_prices_is_not_a_price():
    assert wall.price("بخمسة وثلاثين درهم والله يا ولدي") == "بخمسة وثلاثين درهم"
    assert wall.price("ب35 درهم") == "ب35 درهم" and wall.price("35") == "35"
    for bad in (None, "", "الكيلو", "بخمسة أو بستة", "0401234567", "صفر خمسين ثلاثة وعشرين خمسة وأربعين"):
        assert wall.price(bad) is None, bad


HER = ("أنا أم سعيد أعيش مع عيالي جنب المسجد وزوجي مات الله يرحمه وأبيع خلاص الكيلو بخمسة وثلاثين درهم "
       "ودبس التمر العلبة بعشرين درهم وعسل بعشرين درهم لا خلاص بأربعين درهم و")


def said(words, name, unit=None, price=None):
    return wall.phrase(words, {"name_quote": name, "unit_quote": unit, "price_quote": price})


def test_only_the_name_the_unit_and_the_price_are_shown_from_a_talk_without_punctuation():
    assert said(HER, "خلاص", "الكيلو", "بخمسة وثلاثين درهم") == [["وأبيع خلاص الكيلو", False], ["بخمسة وثلاثين درهم", True]]
    assert said(HER, "دبس التمر", "العلبة", "بعشرين درهم") == [["ودبس التمر العلبة", False], ["بعشرين درهم", True]]
    assert said(HER, "عسل", None, "بعشرين درهم") == [["وعسل", False], ["بعشرين درهم", True]]  # its own twenty, not the syrup's
    assert said(HER, "عسل") == [["وعسل", False]]
    assert said(HER, "سكر") is None


def test_a_corrected_price_is_shown_with_the_words_that_corrected_it():
    assert said(HER, "خلاص", "الكيلو", "بأربعين درهم") == [["خلاص", False], ["بأربعين درهم", True]]


def test_words_between_the_name_and_the_price_are_a_gap():
    words = "أبيع خلاص كان زوجي يزرعه الله يرحمه الكيلو بخمسة وثلاثين درهم"
    assert said(words, "خلاص", "الكيلو", "بخمسة وثلاثين درهم") == [["أبيع خلاص … الكيلو", False], ["بخمسة وثلاثين درهم", True]]
    # and her life does not come in through the agent's own pointers
    assert said(words, "خلاص", None, "كان زوجي يزرعه الله يرحمه الكيلو بخمسة وثلاثين درهم")[1] == ["بخمسة وثلاثين درهم", True]


def test_a_phrase_is_never_longer_than_ten_words():
    name = "كيكة التمر الكبيرة بالجوز واللوز والعسل والفستق والزعفران"
    words = f"عندي {name} الصينية الكبيرة لعشرة أشخاص بألف ومية وخمسة وعشرين درهم"
    parts = said(words, name, "الصينية الكبيرة لعشرة أشخاص", "بألف ومية وخمسة وعشرين درهم")
    assert parts[1] == ["بألف ومية وخمسة وعشرين درهم", True]
    assert len([w for text, _ in parts for w in text.split() if w != "…"]) <= wall.WORDS


def test_a_price_said_first_is_shown_first():
    assert said("بعشرين درهم الدبس", "الدبس", None, "بعشرين درهم") == [["بعشرين درهم", True], ["الدبس", False]]


def test_the_rehearsal_is_cut_by_the_same_rule():
    seller = json.loads((Path(__file__).resolve().parents[2] / "data" / "sellers" / "S-00.json").read_text(encoding="utf-8"))
    cut = [wall.phrase(seller["transcript_ar"], {f"{k}_quote": v for k, v in p["quotes"].items()}) for p in seller["products"]]
    assert cut[0] == [["عندنا تمر خلاص … العلبة كيلو", False], ["بخمسة وثلاثين درهم", True]] and cut[3] == [["واللقيمات", False]]
