"""What was really said on the call, checked by code before an order is saved.

The voice service sends the conversation so far with each `set_order_status` (its own `system__conversation_history`
variable: the agent cannot write it). Every answer, a yes or a no, takes two calls of the tool. The first saves nothing
and gives the exact words to read to her. The second saves only if, since that very read-back, the agent has said the item,
the amount and the price, and all she has said is a clear yes. A maybe, a "yes, but", a new number or silence is not a yes.
One yes belongs to one read-back, so it can never save a second order, another amount or another answer.

This reads words, not meaning. It cannot tell who is speaking, and it relies on what the voice service heard.
The conversation is used for this one check: it is never stored and never logged."""

from __future__ import annotations

import json
import re
import unicodedata

from onboard import numbers

MAX_ASKS = 3  # after this many read-backs without a clear yes, the request stays waiting and a person follows up
YES = {
    *"نعم اي ايه اييه ايي هيه هيي ايوه ايوا اجل بلي صح صحيح مضبوط تمام اكيد موافق موافقه زين طيب اوكي اوك اوكيه ماشي اقدر نقدر".split(),
    *"yes yeah yep yup yah correct right ok okay sure exactly confirm confirmed absolutely".split(),
    *"हाँ हां हा जी ठीक सही बिल्कुल".split(), *"ہاں جی ٹھیک صحیح بالکل درست".split(), *"അതെ ശരി ഉവ്വ് ഓക്കെ ഓക്കേ".split(),
}  # fmt: skip
NOT_YES = {
    *"لا لاا كلا مب مو مش ما ماقدر مااقدر غلط خطا لحظه لحظة اصبر اصبري انتظر انتظري بس الا غير غيري بدل عدل عدلي يمكن مدري ليش كم شو شنو ايش منو".split(),
    *"no nope not don't dont can't cant cannot isn't wrong wait stop only just change instead maybe but what why who how hold".split(),
    *"नहीं ना मत गलत रुको सिर्फ बस शायद क्या".split(), *"نہیں مت غلط رکو صرف بس شاید کیا".split(), *"അല്ല വേണ്ട ഇല്ല തെറ്റ് എന്ത്".split(),
}  # fmt: skip
SPLIT = re.compile(r"[\s،؛؟۔,;:!?.\"«»()\[\]{}/।–-]+")
JOINED = re.compile(r"^(?:و|ف)(?=\w{2})")
EN = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                 "seventeen eighteen nineteen".split())}
EN_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
PAIR = re.compile(r"\b(?:صندوقين|كيلوين|علبتين|حبتين|قطعتين|كرتونين|كيسين|قوطيين|درزنين)\b")
# The words in our own read-back of a no (server/agent_tools.py). A yes to "we refuse it" can never save a yes, or the reverse.
REFUSAL = re.compile(r"نرفض|cannot do|मना|انکار|നിരസി")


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
    w = [JOINED.sub("", x) if x not in YES | NOT_YES else x for x in words(said)]
    return bool(w) and len(w) <= 12 and "؟" not in said and "?" not in said and any(x in YES for x in w) \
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


def _exchanges(rows: list[dict]) -> list[tuple[str, str]]:
    """[(what the agent said, what she then said), ...]"""
    out, agent, hers = [], "", ""
    for e in rows:
        words_ = str(e.get("message") or "").strip()
        if e.get("role") == "agent" and words_:
            if hers:
                out, agent, hers = [*out, (agent, hers)], "", ""
            agent += " " + words_
        elif e.get("role") == "user" and words_:
            hers += " " + words_
    return [*out, (agent, hers)] if hers else out


def agreed(conversation, order: dict, answer: str, amount: int) -> bool:
    """True if this answer for this request was the last thing read back, in full, she gave a clear yes to it, and nothing
    either of them said after that takes it back or brings in another number."""
    rows = entries(conversation)
    asks = _asks(rows)
    if not asks:
        return False
    at, last = asks[-1]
    if (last.get("saved"), last.get("order_code"), last.get("answer"), last.get("quantity")) != (False, order["order_code"], answer, amount):
        return False
    price = order.get("price_value")
    must = {float(amount)} | ({float(price)} if price is not None else set())
    names = [_plain(n) for n in (order.get("product_names") or {}).values() if n] + [str(order["product_id"]).split("-")[0]]

    def in_full(said: str) -> bool:
        return any(n and n in _plain(said) for n in names) and must <= numbers_said(said) and bool(REFUSAL.search(said)) == (answer == "declined")

    talk = _exchanges(rows[at + 1:])
    for i, (said, hers) in enumerate(talk):
        if in_full(said) and clear_yes(hers, must):
            return all(clear_yes(h, must) and numbers_said(a) <= must for a, h in talk[i + 1:])
    return False
