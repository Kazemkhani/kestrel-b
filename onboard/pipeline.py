"""Voice to shop: one Arabic voice note and up to six photos to a seller's catalogue entry.

    transcribe  her voice note to Arabic text (ElevenLabs Scribe, onboard/providers.py)
    structure   the language model points at her words: product names, units,
                prices and delivery as exact quotes from the transcript. It never
                writes a number; any number it offers is ignored and flagged.
    check       code keeps only quotes that stand in the transcript and reads every
                price from her words (onboard/numbers.py). A price she did not say
                stays null with a reason, never invented.
    translate   en, hi, ur, ml, ru, zh by the language model; a translation that
                adds a number the Arabic does not hold is dropped. All marked
                machine made.
    read back   the Arabic read-back the teammate reads to her, and its hash
    approve     only with approve=True and the hash of the draft that was read
                back; nothing else reaches the live catalogue (publish).

The models are passed in (`models`), so tests use a stub and replay recorded
outputs; onboard/providers.py has the real calls. docs/CONTRACT.md section
2.1.1 is the shape.
"""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import re
import shutil
import unicodedata
from pathlib import Path

from onboard import numbers
from onboard.photos import clean_photo

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("ar", "en", "hi", "ur", "ml", "ru", "zh")
TARGETS = LANGS[1:]
SELLER_CODE = re.compile(r"^S-\d\d$")
MAX_PHOTOS = 6
MAX_PRODUCTS = 12
NUMBER_KEYS = ("price", "price_value", "value", "amount", "price_aed")
# 7 or more digits with any separators between them (spaces, hyphens, dots, slashes, commas, brackets).
PHONE_LIKE = re.compile(r"\+?\(?\d(?:[\s\-./,()\u060c\u066b\u066c]*\d){6,}")
REMOVED_AR = "[رقم محذوف]"
ARABIC_DIGITS = str.maketrans("0123456789.", "٠١٢٣٤٥٦٧٨٩٫")
AUDIO_TYPES = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav", ".ogg": "audio/ogg", ".webm": "audio/webm", ".aac": "audio/aac"}

STANDIN_SOURCE = (
    "STAND-IN: said in an invented voice note made with a machine voice and read from its "
    "transcript by code; not stated by any seller"
)
STANDIN_ASSUMPTION = "an invented price for the stand-in seller, so voice to shop can be shown before any real seller is onboarded"


class OnboardError(Exception):
    """The inputs cannot make a draft (the message says what to do)."""


class NotApproved(Exception):
    """Publishing was refused: no explicit approval of the draft that was read back."""


def draft_hash(draft: dict) -> str:
    body = {k: v for k, v in draft.items() if k != "read_back_sha256"}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _slug(text: str, taken: set[str], name_ar: str, unit_ar: str | None) -> str:
    """The product's name in her page's addresses. She never hears it, so anything like a phone number is refused.

    With no usable English name it is made from her own words for the product, never from its place in the list: made
    again in another order, her shop would then give one product's address to another, and a buyer's open page or saved
    basket would order the wrong thing."""
    text = "" if len(re.findall(r"[0-9]", text or "")) >= 7 else (text or "")
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]
    if not slug or re.fullmatch(r"(?:product|item)?-?\d*", slug):
        own = numbers.normalise(name_ar) + "\n" + numbers.normalise(unit_ar)
        slug = "p-" + hashlib.sha256(own.encode("utf-8")).hexdigest()[:8]
    base, n = slug, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    taken.add(slug)
    return slug


def _mask_phones(text: str) -> tuple[str, bool]:
    """Remove anything that could be a phone number from her words, in any form:
    digits of any script (Arabic-Indic too) with any separators, 7 or more in a
    run, and 7 or more digits said one by one as words ("صفر خمسة صفر ...")."""
    plain = "".join(str(unicodedata.digit(c)) if unicodedata.digit(c, None) is not None else c for c in text)
    found = False

    def digits(m: re.Match) -> str:
        nonlocal found
        found = True
        return REMOVED_AR

    plain = PHONE_LIKE.sub(digits, plain)
    words = plain.split()
    kept, run = [], []
    for word in words + [""]:
        if word and numbers.is_digit_word(word):
            run.append(word)
            continue
        if len(run) >= 7:
            found = True
            kept.append(REMOVED_AR)
        else:
            kept.extend(run)
        run = []
        if word:
            kept.append(word)
    return " ".join(kept), found


def _price(value: float | None, quote: str | None, why: str | None, date: str, standin: bool,
           where: str = "in her voice note", noted: str = "") -> dict:
    price = {"value": value, "unit": "AED"}
    if standin:
        price.update(kind="simulated", source=STANDIN_SOURCE, assumption=STANDIN_ASSUMPTION)
    else:
        price.update(
            kind="measured",
            source=f"stated by the seller on {date} {where}{noted}, read back to her and confirmed before publishing",
        )
    if value is None:
        price["why_missing"] = (
            f"the seller did not say a price {where}: ask her"
            if quote is None
            else f"the price words could not be read: {why}"
        )
    return price


def _ar_number(value: float) -> str:
    return f"{value:g}".translate(ARABIC_DIGITS)


def read_back(draft: dict) -> tuple[str, str]:
    """The Arabic the teammate reads aloud to the seller, and an English gloss for the teammate."""
    ar = ["للتأكيد قبل النشر، هذا ما سمعناه:"]
    en = ["To confirm before publishing, this is what we heard:"]
    ar.append(f"اسم المتجر في الصفحة: {draft['stall_name']['ar']}.")  # it is the page's title: she must hear it too
    en.append(f"Shop name on the page: {draft['stall_name'].get('en', draft['stall_name']['ar'])}.")
    for i, p in enumerate(draft["products"], start=1):
        n = _ar_number(i)
        unit = p["unit_label"].get("ar")
        price = p["price"]["value"]
        ar.append(
            f"المنتج {n}: {p['names']['ar']}. "
            + (f"الوحدة: {unit}. " if unit else "لم تُذكر الوحدة. ")
            + (f"السعر: {_ar_number(price)} درهم." if price is not None else "لم يُذكر السعر.")
            + (f" الصورة {_ar_number(int(p['photo_file'][1:-4]))}." if p.get("photo_file") else "")
        )
        en.append(
            f"Product {i}: {p['names'].get('en', p['names']['ar'])}. "
            + (f"Unit: {p['unit_label'].get('en', unit)}. " if unit else "No unit said. ")
            + (f"Price: {price:g} AED." if price is not None else "No price said: ask her.")
            + (f" Photo {p['photo_file']}." if p.get("photo_file") else "")
        )
    if draft["description"].get("ar"):
        ar.append(f"الوصف في الصفحة: {draft['description']['ar']}")
        en.append(f"Description on the page: {draft['description'].get('en', draft['description']['ar'])}")
    if draft["delivery"].get("ar"):
        ar.append(f"التسليم: {draft['delivery']['ar']}.")
        en.append(f"Delivery: {draft['delivery'].get('en', draft['delivery']['ar'])}.")
    ar.append("صوتك يظهر في الصفحة: نعم." if draft["voice_playable"] else "صوتك لا يظهر في الصفحة، الكلام فقط مكتوب.")
    en.append("Her voice plays on the page: yes." if draft["voice_playable"] else "Her voice does not play; her words show as text.")
    if draft.get("order_via") == "silah_call":
        ar.append("المشترون يطلبون من صفحتك، وصلة تتصل بك تقرأ لك كل طلب.")
        en.append("Buyers order on her page, and Silah calls her to read each request.")
    elif draft.get("order_via") == "whatsapp":
        ar.append("المشترون يرسلون لك على واتساب.")
        en.append("Buyers message her on WhatsApp.")
    ar.append("هل هذا كله صحيح؟")
    en.append("Is all of this right?")
    return "\n".join(ar), "\n".join(en)


def make_draft(
    *,
    seller_code: str,
    audio_path: Path,
    photo_paths: list[Path],
    models,
    market: dict,
    stall_kind: str,
    date: str,
    work_dir: Path,
    voice_playable: bool = False,
    consent_tier: int | None = None,
    standin: bool = False,
    stall_name: dict | None = None,
    publish_transcript: bool = False,
) -> dict:
    if not SELLER_CODE.match(seller_code or ""):
        raise OnboardError("the seller code must be S-nn, for example S-01")
    if publish_transcript and not standin:
        raise OnboardError("a transcript is published only for the invented stand-in seller, never a real seller's")
    if len(photo_paths) > MAX_PHOTOS:
        raise OnboardError("at most six product photos")
    audio_path = Path(audio_path)
    mime = AUDIO_TYPES.get(audio_path.suffix.lower())
    if mime is None:
        raise OnboardError(f"audio must be one of {', '.join(sorted(AUDIO_TYPES))}")
    flags: list[str] = []

    transcript, masked = _mask_phones(models.transcribe(audio_path.read_bytes(), mime).strip())
    if masked:
        flags.append("a phone-shaped number removed from the transcript (it never reaches a page)")
    raw = models.structure(transcript) or {}
    return _draft_from(
        transcript=transcript, raw=raw, flags=flags, seller_code=seller_code, audio_path=audio_path,
        photo_paths=photo_paths, models=models, market=market, stall_kind=stall_kind, date=date,
        work_dir=work_dir, voice_playable=voice_playable, consent_tier=consent_tier, standin=standin,
        stall_name=stall_name, publish_transcript=publish_transcript,
    )


def make_draft_from_call(
    *,
    seller_code: str,
    words_ar: str,
    raw: dict,
    models,
    market: dict,
    stall_kind: str,
    date: str,
    work_dir: Path,
    standin: bool = False,
    consent_tier: int | None = None,
    order_via: str = "whatsapp",
) -> dict:
    """The phone line's path (docs/PHONE-ROUTE.md P1): her words as the call heard them and the
    agent's pointers into them, instead of a voice note. The same checks as make_draft: every name, unit and
    price must stand in her words, and code reads every price. No audio and no photos are kept from a call
    (the call's own recording stays with the phone provider); a runner adds photos later."""
    if not SELLER_CODE.match(seller_code or ""):
        raise OnboardError("the seller code must be S-nn, for example S-01")
    words, masked = _mask_phones((words_ar or "").strip())
    if not words:
        raise OnboardError("no words from the call: ask her again what she sells")
    if order_via not in ("whatsapp", "silah_call"):
        raise OnboardError("order_via must be whatsapp or silah_call")
    flags = ["a phone-shaped number removed from her words (it never reaches a page)"] if masked else []
    draft = _draft_from(
        transcript=words, raw=raw if isinstance(raw, dict) else {}, flags=flags, seller_code=seller_code,
        audio_path=None, photo_paths=[], models=models, market=market, stall_kind=stall_kind, date=date,
        work_dir=work_dir, voice_playable=False, consent_tier=consent_tier, standin=standin, stall_name=None,
        publish_transcript=False, source="call", order_via=order_via,
    )
    return draft


def _draft_from(*, transcript: str, raw: dict, flags: list[str], seller_code: str, audio_path: Path | None,
                photo_paths: list[Path], models, market: dict, stall_kind: str, date: str, work_dir: Path,
                voice_playable: bool, consent_tier: int | None, standin: bool, stall_name: dict | None,
                publish_transcript: bool, source: str = "voice note", order_via: str | None = None) -> dict:
    where = "on her Silah call" if source == "call" else "in her voice note"
    noted = ", as the phone agent wrote it down" if source == "call" else ""  # no separate transcript on a call
    products, taken = [], set()
    for i, rp in enumerate((raw.get("products") or [])[:MAX_PRODUCTS]):
        if any(k in rp for k in NUMBER_KEYS) or any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in rp.values()):
            flags.append(f"product {i + 1}: the model offered a number; ignored (prices come only from her words)")
        name_q = rp.get("name_quote")
        if not numbers.in_transcript(name_q, transcript):
            flags.append(f"product {i + 1}: name not heard in the transcript ({name_q!r}); removed")
            continue
        unit_q = rp.get("unit_quote")
        if unit_q is not None and not numbers.in_transcript(unit_q, transcript):
            flags.append(f"{name_q}: unit not heard in the transcript ({unit_q!r}): ask the seller")
            unit_q = None
        price_q = rp.get("price_quote")
        value, why = numbers.price_in_transcript(price_q, transcript) if price_q else (None, None)
        if value is None:
            flags.append(f"{name_q}: price not heard" + (f" ({why})" if why else "") + ": ask the seller")
        product = {
            "product_id": _slug(rp.get("slug") or "", taken, name_q, unit_q),
            "names": {"ar": name_q},
            "unit_label": {"ar": unit_q} if unit_q else {},
            "price": _price(value, price_q, why, date, standin, where, noted),
            "quotes": {"name": name_q, "unit": unit_q, "price": price_q if value is not None else None},
            "photo_file": None,
        }
        if not unit_q:
            product["unit_why_missing"] = f"the seller did not say a unit {where}"
        products.append(product)
    if not products:
        raise OnboardError(f"no product was heard {where}: ask her again, naming each product")

    description = (raw.get("description_ar") or "").strip()
    if description and not numbers.numbers_in_arabic(description) <= numbers.numbers_in_arabic(transcript):
        flags.append("description added a number her words do not hold; dropped")
        description = ""
    delivery = raw.get("delivery_quote")
    if delivery is not None and not numbers.in_transcript(delivery, transcript):
        flags.append("delivery words not heard in the transcript; dropped")
        delivery = None
    if stall_name is None:
        quote = raw.get("stall_name_quote")
        stall_name = {"ar": quote} if numbers.in_transcript(quote, transcript) else {"ar": f"الكشك {seller_code}"}

    # Translation: every Arabic field, one call. A translation may not add a number.
    fields = {"stall_name": stall_name["ar"]}
    if description:
        fields["description"] = description
    if delivery:
        fields["delivery"] = delivery
    for i, p in enumerate(products):
        fields[f"name:{i}"] = p["names"]["ar"]
        if p["unit_label"]:
            fields[f"unit:{i}"] = p["unit_label"]["ar"]
    translated = models.translate(fields) or {}
    out: dict[str, dict[str, str]] = {key: {"ar": text} for key, text in fields.items()}
    for lang in TARGETS:
        got = translated.get(lang) or {}
        for key, source in fields.items():
            text = got.get(key)
            if not isinstance(text, str) or not text.strip():
                flags.append(f"{lang} {key}: no translation; the page shows another language")
            elif not numbers.adds_no_number(source, text):
                flags.append(f"{lang} {key}: the translation added a number; dropped")
            else:
                out[key][lang] = text.strip()
    for i, p in enumerate(products):
        p["names"] = out[f"name:{i}"]
        if p["unit_label"]:
            p["unit_label"] = out[f"unit:{i}"]
    languages = ["ar"] + [lang for lang in TARGETS if all(lang in out[f"name:{i}"] for i in range(len(products)))]

    media = Path(work_dir) / "media"
    if media.exists():
        shutil.rmtree(media)
    media.mkdir(parents=True)
    voice_file = None
    if audio_path is not None:
        voice_file = "voice" + audio_path.suffix.lower()
        shutil.copyfile(audio_path, media / voice_file)  # her audio, unchanged
    for i, src in enumerate(photo_paths):
        name = f"p{i + 1}.jpg"
        clean_photo(Path(src), media / name)
        if i < len(products):
            products[i]["photo_file"] = name
        else:
            flags.append(f"photo {i + 1} has no product (photos go to products in the order she named them)")

    draft = {
        "draft_version": 1,
        "status": "draft",
        "standin": standin,
        "seller_code": seller_code,
        "date": date,
        "market": market,
        "stall_kind": stall_kind,
        "consent_tier": consent_tier,
        "voice_playable": voice_playable,
        "voice_note_file": voice_file,
        "transcript_ar": transcript,
        "publish_transcript": publish_transcript,
        "stall_name": out["stall_name"],
        "description": out.get("description", {}),
        "delivery": out.get("delivery", {}),
        "products": products,
        "languages": languages,
        "machine_translated_languages": languages[1:],
        "flags": flags,
        "made_by": {
            "speech_to_text": getattr(models, "stt_model", "stub"),
            "text_model": getattr(models, "text_model", "stub"),
        },
    }
    if order_via is not None:  # the phone path: how buyers reach her, part of what she approves
        draft["order_via"] = order_via
    draft["read_back_ar"], draft["read_back_en"] = read_back(draft)
    draft["read_back_sha256"] = draft_hash(draft)
    return draft


def approve(draft: dict, *, approve: bool, sha: str, when: str, media_base: str | None = None) -> dict:
    """The public catalogue entry, only for the exact draft that was read back and approved."""
    if approve is not True:
        raise NotApproved("not approved: read the read-back to the seller, then pass --approve")
    if not sha or sha != draft.get("read_back_sha256") or draft_hash(draft) != sha:
        raise NotApproved("this is not the draft that was read back (its hash differs): make the read-back again")
    code = draft["seller_code"]
    base = media_base if media_base is not None else f"m/{code}"
    invented = draft.get("publish_transcript") is True and draft.get("standin") is True
    products = []
    for p in draft["products"]:
        entry = {k: p[k] for k in ("product_id", "names", "unit_label", "price")}
        if invented:  # her raw words were never read back to her: only the invented stand-in's are public
            entry["quotes"] = p["quotes"]
        if "unit_why_missing" in p:
            entry["unit_why_missing"] = p["unit_why_missing"]
        entry["photo"] = f"{base}/{p['photo_file']}" if p.get("photo_file") else None
        products.append(entry)
    entry = {
        "seller_code": code,
        "stall_name": draft["stall_name"],
        "market": draft["market"],
        "stall_kind": draft["stall_kind"],
        "products": products,
        # Her transcript is never published unless asked (the invented stand-in): the page
        # shows the short description she heard in the read-back and approved.
        "intro_ar": draft["description"].get("ar", ""),
        "intro_en": draft["description"].get("en", ""),
        "intro": draft["description"],
        "description": draft["description"],
        "delivery": draft["delivery"],
        "languages": draft["languages"],
        "machine_translated_languages": draft["machine_translated_languages"],
        "arabic_checked_by_role": None,
        "consent_tier": draft["consent_tier"],
        "voice_playable": draft["voice_playable"],
        "voice_note": f"{base}/{draft['voice_note_file']}" if draft["voice_playable"] else None,
        "stickers": [],
        "status": "open",
        "made_by": dict(draft["made_by"], made_on=draft["date"], approved_at=when, read_back_sha256=sha),
    }
    if draft.get("order_via") in ("whatsapp", "silah_call"):  # docs/CONTRACT.md 2.1.2
        entry["order_via"] = draft["order_via"]
    if invented:
        entry["transcript_ar"] = draft["transcript_ar"]
    return entry


def published_files(draft: dict) -> list[str]:
    """The media files an approved entry names: her voice note only if she agreed, and the photos."""
    files = [draft["voice_note_file"]] if draft["voice_playable"] else []
    return files + [p["photo_file"] for p in draft["products"] if p.get("photo_file")]


def save_draft(draft: dict, work_dir: Path) -> Path:
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "draft.json").write_text(json.dumps(draft, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (work_dir / "read-back.txt").write_text(draft["read_back_ar"] + "\n\n" + draft["read_back_en"] + "\n", encoding="utf-8")
    return work_dir / "draft.json"


def load_draft(work_dir: Path) -> dict:
    return json.loads((Path(work_dir) / "draft.json").read_text(encoding="utf-8"))


def _keep_photos(entry: dict, live: dict | None) -> None:
    """A phone call brings no photograph. A product she sells under the same Arabic name keeps the one it has online."""
    have = {(p.get("names") or {}).get("ar"): p["photo"] for p in (live or {}).get("products") or [] if p.get("photo")}
    for p in entry["products"]:
        p["photo"] = p["photo"] or have.get(p["names"]["ar"])


def publish(draft: dict, *, approve: bool, sha: str, private_dir: Path, work_dir: Path, when: str | None = None,
            keep_photos: bool = False) -> dict:
    """Write the approved entry to the live catalogue (docs/CONTRACT.md section 3):
    private/catalogue/<code>.json and private/media/<code>/ on a laptop, or the
    private bucket when SILAH_PRIVATE_BUCKET is set and OFFLINE is not 1."""
    from datetime import datetime, timedelta, timezone

    when = when or datetime.now(timezone(timedelta(hours=4))).replace(microsecond=0).isoformat()
    entry = _approve_entry(draft, approve=approve, sha=sha, when=when)
    code = entry["seller_code"]
    media = Path(work_dir) / "media"
    files = published_files(draft)

    def body() -> str:
        return json.dumps(dict(entry, fixture=False), ensure_ascii=False, indent=2, sort_keys=True) + "\n"

    bucket = os.environ.get("SILAH_PRIVATE_BUCKET")
    if bucket and os.environ.get("OFFLINE") != "1":
        from server import cloud  # the cloud path; files first, the entry last

        for name in files:
            kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
            cloud.write(bucket, f"media/{code}/{name}", (media / name).read_bytes(), content_type=kind)
        for _ in range(5):  # written only over the page it was built on: another process may be publishing too
            live, generation = cloud.read(bucket, f"catalogue/{code}.json")
            if keep_photos:
                _keep_photos(entry, json.loads(live) if live else None)
            try:
                cloud.write(bucket, f"catalogue/{code}.json", body(), if_generation=generation)
                return entry
            except cloud.Conflict:
                continue
        raise OnboardError("her page kept changing while it was being published: try again")
    private_dir = Path(private_dir)
    (private_dir / "media" / code).mkdir(parents=True, exist_ok=True)
    for name in files:
        shutil.copyfile(media / name, private_dir / "media" / code / name)
    (private_dir / "catalogue").mkdir(parents=True, exist_ok=True)
    path = private_dir / "catalogue" / f"{code}.json"
    if keep_photos and path.is_file():
        _keep_photos(entry, json.loads(path.read_text(encoding="utf-8")))
    path.write_text(body(), encoding="utf-8")
    return entry


_approve_entry = approve  # publish() takes an argument named approve


CORRECTABLE = {"stall_name", "description", "intro", "intro_en", "intro_ar", "delivery"}
CORRECTABLE_PRODUCT = {"names", "unit_label"}


def apply_corrections(entry: dict, corrections: dict) -> dict:
    """The seller's wording corrections at approval: her shop's name, description and delivery line, and a
    product's name or unit, per language. Never a price, a quote of her words, or anything else."""
    out = json.loads(json.dumps(entry))
    for key, value in corrections.items():
        if key in CORRECTABLE:
            out[key] = {**out.get(key, {}), **value} if isinstance(value, dict) else value
        elif key == "products":
            by_id = {p["product_id"]: p for p in out["products"]}
            for pid, fields in value.items():
                for field, texts in fields.items():
                    if field not in CORRECTABLE_PRODUCT:
                        raise OnboardError(f"a correction may not change {field}")
                    by_id[pid][field] = {**by_id[pid].get(field, {}), **texts}
        elif key != "note":
            raise OnboardError(f"a correction may not change {key}")
    return out
