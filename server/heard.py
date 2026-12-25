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
    *"نعم اي ايه اييه ايي هيه هيي ايوه ايوا بلي صح صحيح مضبوط تمام اكيد موافق موافقه زين طيب اوكي اوك اوكيه ماشي اقدر نقدر طبعا بالتاكيد حاضر ابشر ابشري يس يب ايو".split(),
    *"بالضبط بالظبط بالزبط مزبوط مظبوط تماما مضبوطه صحيحه موافقين حاضرين اوكاي".split(),  # "exactly", and مضبوط as Egypt and the Levant write it
    *"yes yeah yep yup yah correct right ok okay sure exactly confirm confirmed absolutely tamam aiwa aywa".split(),
    *"हाँ हां हा जी ठीक सही बिल्कुल haan han ji theek sahi bilkul".split(), *"ہاں جی ٹھیک صحیح بالکل درست".split(), *"അതെ അതേ ശരി ശരിയാണ് ഉവ്വ് ഓക്കെ ഓക്കേ".split(),
}  # fmt: skip
NOT_YES = {
    *"لا لاا كلا مب مو مش ما ماقدر مااقدر غلط خطا لحظه لحظة اصبر اصبري انتظر انتظري بس الا غير غيري بدل عدل عدلي يمكن مدري ليش كم شو شنو ايش منو".split(),
    *"no nope not don't dont can't cant cannot isn't wrong wait stop only just change instead maybe but what why who how hold".split(),
    *"नहीं ना मत गलत रुको सिर्फ बस शायद क्या".split(), *"نہیں مت غلط رکو صرف بس شاید کیا".split(), *"അല്ല വേണ്ട ഇല്ല തെറ്റ് എന്ത്".split(),
    # Found by the attack of 25 December. "Not" as the Gulf and formal Arabic say it (موب صح is "not right"), and "no" as it is also written:
    *"موب مهوب مهب ماهو ماهي ماهوب ماني مانيب منيب ليس ليست لست لسنا لاء لع مابي مقدر مانقدر مادري ماعندي مافي ماكو".split(),
    # "but" and "if"; putting it off ("OK, I will see"); a problem or another amount with no number in it; a question with no question mark:
    *"لكن اذا لو بشرط شرط بعدين بشوف اشوف بفكر افكر اسال بسال خلني خليني اتاكد بتاكد مشغول مشغوله دقيقه بخبرك اخبرك ارد برد اقولك بقولك اكلمك بكلمك اكلم كلميني كلمني اتصلي اتصل بشاور اشاور".split(),
    *"مشكله تغير زاد اقل اكثر زيدي زودي زود نقصي نص نصف نصه النص الضعف دبل اجلي اجليه اجله هل كيف وين متي شلون اشلون وش بكم بجم ليه".split(),
    *"if unless except however although though provided later check think ask busy minute problem issue back let see half couple dozen double single both fewer less more changed went higher tell".split(),
    *"nahi nahin nai nahee lekin magar agar par mat".split(), *"नही नहि नहीँ लेकिन पर मगर अगर बाद देखती देखता पता".split(),
    *"نہی نہين لیکن مگر اگر پتہ بتاتی بتاتا دیکھتی دیکھتا".split(), *"പക്ഷേ പക്ഷെ പറ്റില്ല പിന്നെ നോക്കട്ടെ നാളെ".split(),
}  # fmt: skip
# Whole answers that are a yes only as they stand: "of course" is, "good" inside "good bye" or "I'm good, thanks" is not.
WHOLE = {"of course", "that's fine", "sounds good", "that's good", "perfect", "definitely", "alright", "all good", "that is fine", "it's fine", "it is fine",
         "alright then", "fine by me", "تم", "خلاص تم", "اتفقنا", "صار", "معك حق", "صدقت", "هذا هو", "هي", "قبلت", "اوافق", "اجل"}  # اجل alone is "yes indeed"; in "أجّل الطلب" it is "put the order off"
THANKS = re.compile(r"\b(?:thank you(?: very much| so much)?|thanks)\b|(?<!\w)(?:شكرا(?: لك| جزيلا)?|مشكور[هة]?)(?!\w)")  # a whole answer may end with thanks
WEAK = {*"زين طيب تمام اوكي اوك اوكيه ماشي ok okay sure".split()}  # with a goodbye these only end the call: she is asked again
BYE = {*"السلامه باي بااي bye goodbye".split()}
# "No" words that take nothing back. Alone they are still not a yes: she is asked again.
# Thanks and blessings hold a "no" word too (ما قصرتي, لا هنتي, ما شاء الله), and so does "no objection" (ما يخالف, ما عندي مانع).
HARMLESS = re.compile(r"(?<!\w)و?(?:(?:ما ?في|ما فيه|ما عندي|مو|مب|مافيه|ماكو|مش|مفيش|ما ?فيش|بدون|بلا) (?:اي )?مشكل[هة]"
                      r"|ما ?شاء الله|ما قصرت[يو]?|ما تقصر(?:ين)?|لا هنت[يو]?|(?:الله )?لا يهينك|لا يهمك|ما يخالف|ما (?:عندي|في|فيه) مانع|مافي مانع|لا باس|لو سمحت[يو]?)(?!\w)"
                      r"|\bno (?:problem|worries|issues?)\b|\bnot a problem\b|\bwhy not\b")
# What the sentence she heard asked decides two things. After "we refuse it", "I can" takes her no back and "yes, I cannot" only repeats it.
# After "only 2", an "only" beside the amount repeats it too.
CAN = {*"اقدر نقدر موافق موافقه موافقين ابشر ابشري حاضر حاضرين can accept i'll will सकती सकता سکتی سکتا".split()}
CANNOT = re.compile(r"(?<!\w)(?:(?:ما|لا|مو|مب) ?(?:اقدر|نقدر|عندي|استطيع)|ما+قدر|مانقدر|can't|cannot|can not|नहीं कर सकत[ीा]|نہیں کر سکت[یا])(?!\w)")
# "I cannot" repeats her no only if little else is said with it: "yes, I can't hear you" and "I can't refuse it" are not that no.
BESIDE = {*"i we it this that one do make the order request them him now sorry then".split(),
          *"انا احنا والله هذا هذي هذه الطلب طلب عليه عليها اسويه اسويها له لهم الحين اليوم اسف اسفه عذرا السموحه يعني मैं मे ये यह इसे میں یہ اسے".split()}
ONLY = {*"بس فقط only just सिर्फ बस صرف".split()}
ASKING = re.compile(r"(?:(?:is|are) (?:the|it|that|this|there|you)|does|did|which|where|when)\b")  # a question written down with no question mark
LONG = re.compile(r"([^\W\d])\1{2,}")  # a letter drawn out, as a slow speaker is written down: إييي, نعممم, لااا
SPLIT = re.compile(r"[\s،؛؟۔,;:!?.\"«»()\[\]{}/।–-]+")
JOINED = re.compile(r"^(?:و|ف)(?=\w{2})")
EN = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                 "seventeen eighteen nineteen".split())}
EN_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
PAIR = re.compile(r"(?<!\w)(?:و|ب|ل)?(?:ال)?(?:صندوقين|كيلوين|علبتين|علبتان|حبتين|قطعتين|كرتونين|كرتونتين|كيسين|قوطيين|درزنين|سلتين|طبقين|باكيتين|مرتين|زوج|جوز)(?!\w)")
# Amounts the number reader does not know: the formal "one" (علبة واحدة), Egyptian and Levantine forms, and one to ten in Hindi, Urdu and Malayalam.
OTHER = {**dict(zip("واحده اتنين تنتين اتنتين تمانيه تمنيه حداشر اتناشر تلتاشر اربعتاشر خمستاشر ستاشر سبعتاشر تمنتاشر تسعتاشر طنعش دزينه درزن ek teen char paanch".split(),
                    (1, 2, 2, 2, 8, 8, 11, 12, 13, 14, 15, 16, 17, 18, 19, 12, 12, 12, 1, 3, 4, 5))), "ثنتينهم": 2,
         **{w: i for words_ in ("एक दो तीन चार पांच छह सात आठ नौ दस", "ایک دو تین چار پانچ چھ سات آٹھ نو دس", "ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത് പത്ത്")
            for i, w in enumerate(words_.split(), 1)},
         **dict(zip("पाँच बीस तीस चालीस पचास بیس تیس چالیس پچاس".split(), (5, 20, 30, 40, 50, 20, 30, 40, 50)))}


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
    out |= {float(OTHER[x]) for w in words(text) for x in (w, re.sub(r"^(?:و|ب|ل)?(?:ال)?", "", w)) if x in OTHER}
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


def clear_yes(said: str, known: set[float] = frozenset(), answer: str = "accepted", read: frozenset = frozenset(), amount: float | None = None) -> bool:
    """A yes and nothing that takes it back: no "no", "but", "wait" or question, and no number that was not read to her.
    answer: what the sentence she heard was about (accepted, changed or declined). read: the words of that sentence.
    amount: how many she was read, so that "only 35" is never taken for the amount when 35 is the price."""
    if "؟" in said or "?" in said:
        return False
    text, yes, no = HARMLESS.sub(" ", _plain(said)), YES, NOT_YES
    if answer == "declined":
        yes, no = YES - CAN, NOT_YES | CAN
        cannot, text = CANNOT.search(text), CANNOT.sub(" ", text)
        if cannot and any(x not in yes and x not in BESIDE for x in words(text)):
            return False
    elif _flat(THANKS.sub(" ", text)) in WHOLE:
        return True
    w = [LONG.sub(r"\1", x) for x in words(text)]
    w = [JOINED.sub("", x) if x not in yes | no else x for x in w]
    if answer == "changed" and amount is not None and numbers_said(said) == {amount}:  # "yes, only two": only, with nothing beside it but her yes, the amount and words she was read
        rest = [x for x in w if x not in ONLY]
        if all(x in yes or numbers_said(x) or {x, x.removesuffix("s"), x.removesuffix("es")} & read for x in rest):
            w = rest
    if any(x in BYE for x in w) and not any(x in yes - WEAK for x in w) or ASKING.match(" ".join(w)):
        return False
    return bool(w) and len(w) <= 12 and any(x in yes for x in w) and not any(x in no for x in w) and numbers_said(said) <= known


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


def agreed(conversation, code: str, sentences: list[str], known: set[float], answer: str = "accepted", amount: float | None = None) -> bool:
    """True if one of these sentences (the server's own read-back of this answer, in each language) was handed over last for
    this order, was the last thing said to her, and she answered it with a clear yes."""
    return _heard(conversation, code, sentences, known, answer, amount) == (True, True)


def reworded(conversation, code: str, sentences: list[str], known: set[float], answer: str = "accepted", amount: float | None = None) -> bool:
    """True if she gave a clear yes, but to words of the agent that were not the server's sentence: the agent is told so."""
    return _heard(conversation, code, sentences, known, answer, amount) == (False, True)


def _heard(conversation, code: str, sentences: list[str], known: set[float], answer: str, amount: float | None) -> tuple[bool, bool]:
    """(the server's sentence was the last thing said to her, she answered with a clear yes) for the read-back handed over last."""
    rows = entries(conversation)
    asks = _asks(rows)
    if not asks or asks[-1][1].get("saved") is not False or asks[-1][1].get("order_code") != code or asks[-1][1].get("gave_up"):
        return False, False
    said, hers = last_exchange(rows[asks[-1][0] + 1:])
    read = frozenset(w for x in sentences for w in words(x))
    return any(_flat(said).endswith(_flat(x)) for x in sentences), clear_yes(hers, known, answer, read, amount)
