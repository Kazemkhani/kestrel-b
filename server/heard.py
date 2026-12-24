"""What was really said on the call, checked by code before an order is saved.

The voice service sends the conversation so far with each `set_order_status` (its own `system__conversation_history`
variable: the agent cannot write it). Every answer, a yes or a no, takes two calls of the tool. The first saves nothing
and gives one exact sentence with the item, the amount and the price. The second saves only if the last thing the agent said
to her ended with that very sentence, whole, and all she said back is a clear yes. A maybe, a "yes, but", a new number, a cut
sentence or silence is not a yes. One yes belongs to one sentence for one order, so it can never save anything else.

This reads words, not meaning. It cannot tell who is speaking, and it relies on what the voice service heard.
The conversation is used for this one check: it is never stored and never logged."""

from __future__ import annotations

import json
import re
import unicodedata

from onboard import numbers

MAX_ASKS = 3  # after this many read-backs without a clear yes, the request stays waiting and a person follows up
YES = {
    *"نعم اي ايه اييه ايي هيه هيي ايوه ايوا اجل بلي صح صحيح مضبوط تمام اكيد موافق موافقه زين طيب اوكي اوك اوكيه ماشي اقدر نقدر طبعا بالتاكيد حاضر ابشر ابشري يس يب ايو".split(),
    *"yes yeah yep yup yah correct right ok okay sure exactly confirm confirmed absolutely".split(),
    *"हाँ हां हा जी ठीक सही बिल्कुल haan han ji theek sahi".split(), *"ہاں جی ٹھیک صحیح بالکل درست".split(), *"അതെ അതേ ശരി ശരിയാണ് ഉവ്വ് ഓക്കെ ഓക്കേ".split(),
}  # fmt: skip
NOT_YES = {
    *"لا لاا كلا مب مو مش ما ماقدر مااقدر غلط خطا لحظه لحظة اصبر اصبري انتظر انتظري بس الا غير غيري بدل عدل عدلي يمكن مدري ليش كم شو شنو ايش منو".split(),
    *"no nope not don't dont can't cant cannot isn't wrong wait stop only just change instead maybe but what why who how hold".split(),
    *"नहीं ना मत गलत रुको सिर्फ बस शायद क्या".split(), *"نہیں مت غلط رکو صرف بس شاید کیا".split(), *"അല്ല വേണ്ട ഇല്ല തെറ്റ് എന്ത്".split(),
}  # fmt: skip
# Whole answers that are a yes only as they stand: "of course" is, "good" inside "good bye" or "I'm good, thanks" is not.
WHOLE = {"of course", "that's fine", "sounds good", "that's good", "perfect", "definitely", "alright", "all good"}
WEAK = {*"زين طيب تمام اوكي اوك اوكيه ماشي ok okay sure".split()}  # with a goodbye these only end the call: she is asked again
BYE = {*"السلامه باي بااي bye goodbye".split()}
# "No" words that take nothing back. Alone they are still not a yes: she is asked again.
HARMLESS = re.compile(r"(?:ما ?في|ما فيه|ما عندي|مو|مب|مافيه) (?:اي )?مشكل[هة]|\bno (?:problem|worries)\b")
SPLIT = re.compile(r"[\s،؛؟۔,;:!?.\"«»()\[\]{}/।–-]+")
JOINED = re.compile(r"^(?:و|ف)(?=\w{2})")
EN = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                 "seventeen eighteen nineteen".split())}
EN_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
PAIR = re.compile(r"\b(?:صندوقين|كيلوين|علبتين|حبتين|قطعتين|كرتونين|كيسين|قوطيين|درزنين)\b")


def _plain(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFKC", text or "").lower() if unicodedata.category(c) != "Mn" or "ऀ" <= c <= "ൿ")
    return text.replace("ـ", "").translate(str.maketrans("أإآٱىةؤئ’", "اااايهوي'"))


def words(text: str) -> list[str]:
    return [w for w in SPLIT.split(_plain(text)) if w and not w.isdigit()]


def numbers_said(text: str) -> set[float]:
    """Every number in the words, written in digits, Arabic words, English words or an Arabic pair (صندوقين is 2)."""
    out = numbers.digits_in(text) | numbers.numbers_in_arabic(text)
    if PAIR.search(_plain(text)):
        out.add(2.0)
    total, open_ = 0, False
    for w in re.findall(r"[a-z]+", _plain(text)) + [""]:
        if w in EN or w in EN_TENS:
            total, open_ = total + EN.get(w, 0) + EN_TENS.get(w, 0), True
        elif w == "hundred" and open_:
            total *= 100
        elif w != "and" and open_:
            out.add(float(total))
            total, open_ = 0, False
    return out


def clear_yes(said: str, known: set[float] = frozenset()) -> bool:
    """A yes and nothing that takes it back: no "no", "but", "wait" or question, and no number that was not read to her."""
    w = [JOINED.sub("", x) if x not in YES | NOT_YES else x for x in words(HARMLESS.sub(" ", _plain(said)))]
    if "؟" in said or "?" in said:
        return False
    if _flat(said) in WHOLE:
        return True
    if any(x in BYE for x in w) and not any(x in YES - WEAK for x in w):
        return False
    return bool(w) and len(w) <= 12 and any(x in YES for x in w) \
        and not any(x in NOT_YES for x in w) and numbers_said(said) <= known | {1.0 for x in w if x in ("واحد", "one")} & known


def entries(conversation) -> list[dict]:
    try:
        data = json.loads(conversation) if isinstance(conversation, str) else conversation
        got = data.get("entries") if isinstance(data, dict) else None
    except ValueError:
        return []
    return [e for e in got if isinstance(e, dict)] if isinstance(got, list) else []


def _asks(rows: list[dict]) -> list[tuple[int, dict]]:
    """(row, answer) for every earlier answer of set_order_status in this call, oldest first."""
    out = []
    for i, e in enumerate(rows):
        for r in e.get("tool_results") if isinstance(e.get("tool_results"), list) else []:
            if not isinstance(r, dict) or r.get("tool_name") != "set_order_status":
                continue
            try:
                v = json.loads(r.get("result_value") or "")
            except (ValueError, TypeError):
                v = {}
            out.append((i, v if isinstance(v, dict) else {}))
    return out


def times_asked(conversation, code: str) -> int:
    return sum(v.get("saved") is False and v.get("order_code") == code for _, v in _asks(entries(conversation)))


def last_exchange(rows: list[dict]) -> tuple[str, str]:
    """(what the agent said just before her last words, her last words)."""
    turns = [(e["role"], str(e["message"]).strip()) for e in rows if e.get("role") in ("agent", "user") and str(e.get("message") or "").strip()]
    marks = [len(turns)]
    for who in ("agent", "user", "agent"):  # back over what came after her words, her words, and what came before them
        i = marks[-1]
        while i and turns[i - 1][0] == who:
            i -= 1
        marks.append(i)
    _, end, hers, said = marks
    return " ".join(w for _, w in turns[said:hers]), " ".join(w for _, w in turns[hers:end])


def _flat(text: str) -> str:
    """Letters and numbers alone, numerals of any script as 0 to 9."""
    return " ".join(w for w in SPLIT.split("".join(str(unicodedata.digit(c)) if unicodedata.digit(c, None) is not None else c for c in _plain(text))) if w)


def agreed(conversation, code: str, sentences: list[str], known: set[float]) -> bool:
    """True if one of these sentences (the server's own read-back of this answer, in each language) was handed over last for
    this order, was the last thing said to her, and she answered it with a clear yes."""
    rows = entries(conversation)
    asks = _asks(rows)
    if not asks or asks[-1][1].get("saved") is not False or asks[-1][1].get("order_code") != code or asks[-1][1].get("gave_up"):
        return False
    said, hers = last_exchange(rows[asks[-1][0] + 1:])
    return clear_yes(hers, known) and any(_flat(said).endswith(_flat(x)) for x in sentences)
