"""What was really said on the call, checked by code before an order is saved.

The voice service sends the conversation so far with each `set_order_status` (its own `system__conversation_history`
variable: the agent cannot write it). An order is saved only if the last thing the agent said held the item, the amount
and the price, and the last thing the seller said is a clear yes and nothing else. A maybe, a "yes, but", a new number
or silence is not a yes: the server answers with the exact words to read to her, and saves nothing.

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
NO = {*"لا لاا كلا مب مو مش ما ماقدر مااقدر".split(), *"no nope not can't cant cannot don't dont".split(), *"नहीं ना मत".split(), *"نہیں مت".split(), *"അല്ല വേണ്ട ഇല്ല".split()}
SPLIT = re.compile(r"[\s،؛؟۔,;:!?.\"«»()\[\]{}/।–-]+")
JOINED = re.compile(r"^(?:و|ف)(?=\w{2})")
EN = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                 "seventeen eighteen nineteen".split())}
EN_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
PAIR = re.compile(r"\b(?:صندوقين|كيلوين|علبتين|حبتين|قطعتين|كرتونين|كيسين|قوطيين|درزنين)\b")
OTHER_SCRIPT = re.compile(r"[ऀ-ॿഀ-ൿٹڈڑںےہک]")  # Hindi, Malayalam, Urdu: number words we cannot read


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


def clear_no(said: str) -> bool:
    return any(x in NO for x in words(said)) and not any(x in YES - {"اقدر", "نقدر"} for x in words(said))


def entries(conversation) -> list[dict]:
    try:
        data = json.loads(conversation) if isinstance(conversation, str) else conversation
        got = data.get("entries") if isinstance(data, dict) else None
    except ValueError:
        return []
    return [e for e in got if isinstance(e, dict)] if isinstance(got, list) else []


def last_exchange(rows: list[dict]) -> tuple[str, str]:
    """(what the agent said just before her last words, her last words)."""
    hers = [i for i, e in enumerate(rows) if e.get("role") == "user" and str(e.get("message") or "").strip()]
    if not hers:
        return "", ""
    end, start = hers[-1], hers[-2] if len(hers) > 1 else -1
    said = " ".join(str(e.get("message") or "") for e in rows[start + 1:end] if e.get("role") == "agent")
    return said, str(rows[end]["message"])


def asked_before(rows: list[dict], code: str) -> list[int]:
    """The amounts this server already asked her to confirm for this request, oldest first."""
    out = []
    for e in rows:
        for r in e.get("tool_results") or []:
            try:
                v = json.loads(r.get("result_value") or "") if r.get("tool_name") == "set_order_status" else {}
            except (ValueError, TypeError, AttributeError):
                continue
            if isinstance(v, dict) and v.get("saved") is False and v.get("order_code") == code:
                out.append(v.get("quantity"))
    return out


def agreed(conversation, order: dict, amount: int) -> bool:
    """True if the item, this amount and the price were read to her last, and she then gave a clear yes."""
    rows = entries(conversation)
    read, hers = last_exchange(rows)
    price = order.get("price_value")
    must = {float(amount)} | ({float(price)} if price is not None else set())
    if not clear_yes(hers, must):
        return False
    names = [_plain(n) for n in (order.get("product_names") or {}).values() if n] + [str(order["product_id"]).split("-")[0]]
    said = _plain(read)
    if any(n and n in said for n in names) and must <= numbers_said(read):
        return True
    # In Hindi, Urdu or Malayalam the number words cannot be read here: her yes counts only straight after our own read-back.
    asked = asked_before(rows, order["order_code"])
    return bool(asked) and asked[-1] == amount and len(read) > 20 and bool(OTHER_SCRIPT.search(read))


def refused(conversation) -> bool:
    """True if one of her last two answers is a clear no."""
    hers = [str(e.get("message") or "") for e in entries(conversation) if e.get("role") == "user"]
    return any(clear_no(x) for x in hers[-2:])
