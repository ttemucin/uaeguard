"""Detectors for UAE-specific personal data.

Each detector pairs a pattern with a validator where one exists, so a
15-digit number is only reported as an Emirates ID when its check digit is
right. Detection runs on a canonical copy of the text (Arabic-Indic digits, typographic
dashes and invisible marks become ASCII), which keeps character offsets identical to the
original.

Scores are rough confidence levels, not probabilities:

* 0.95  pattern plus a passed checksum
* 0.75-0.85  distinctive pattern, no checksum available
* 0.5-0.6  weak pattern; raised by 0.25 when a keyword such as "TRN" or
  "هاتف" appears just before the match
* 0.4  pattern matched but the checksum failed (only with ``strict=False``)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from ..text.normalize import canonicalize_for_matching
from .mrz import find_mrz

EMIRATES_ID = "UAE_EMIRATES_ID"
IBAN = "UAE_IBAN"
PHONE = "UAE_PHONE"
TRN = "UAE_TRN"
PO_BOX = "UAE_PO_BOX"
ID_MRZ = "UAE_ID_MRZ"


@dataclass(frozen=True)
class Entity:
    type: str
    start: int
    end: int
    text: str
    score: float


# --------------------------------------------------------------------------
# Validators
# --------------------------------------------------------------------------

def luhn_valid(digits: str) -> bool:
    """Standard Luhn check over a string of ASCII digits."""
    if not digits or not digits.isascii() or not digits.isdigit():
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def emirates_id_valid(value: str) -> bool:
    """784-YYYY-NNNNNNN-C: 15 digits, country code 784, Luhn check digit.

    The Luhn rule is community-documented rather than published by the
    issuing authority; it has been confirmed against a small number of
    real cards.
    """
    digits = re.sub(r"[\s\-./]", "", canonicalize_for_matching(value))
    if len(digits) != 15 or not digits.isascii() or not digits.isdigit():
        return False
    if not digits.startswith("784"):
        return False
    if not 1900 <= int(digits[3:7]) <= date.today().year:
        return False
    return luhn_valid(digits)


def iban_valid(value: str) -> bool:
    """UAE IBAN: 'AE' + 2 check digits + 3-digit bank code + 16-digit account,
    validated with the ISO 13616 mod-97 check."""
    iban = re.sub(r"[\s\-]", "", canonicalize_for_matching(value)).upper()
    if not re.fullmatch(r"AE[0-9]{21}", iban):
        return False
    rearranged = iban[4:] + iban[:4]
    numeric = "".join(str(int(c, 36)) for c in rearranged)
    return int(numeric) % 97 == 1


# --------------------------------------------------------------------------
# Patterns. [0-9] is used instead of \d on purpose: the text has already
# been canonicalised, and \d would also match digits of other scripts.
# --------------------------------------------------------------------------

_SEP = r"[ \-.]?"        # between groups of a phone number or TRN
_ID_SEP = r"[ \-./]?"    # Emirates IDs are also written with slashes
_NOT_NUM_BEFORE = r"(?<![0-9+])(?<![0-9][.,])"
_NOT_NUM_AFTER = r"(?![0-9])(?![.,][0-9])"
# Numbers without a "+" are easy to confuse with product codes and hex
# values, so they must not be glued to Latin letters or follow "ABC-".
_NOT_CODE_BEFORE = r"(?<![A-Za-z#_])(?<![A-Z0-9]-)"
_NOT_CODE_AFTER = r"(?![A-Za-z_])(?!-[A-Z])"

_EID_RE = re.compile(
    rf"(?<![0-9])(?<![0-9][.,])784{_ID_SEP}[0-9]{{4}}{_ID_SEP}[0-9]{{7}}{_ID_SEP}[0-9](?![0-9])"
)

_IBAN_RE = re.compile(
    r"(?<![A-Za-z0-9])AE[ \-]?[0-9]{2}(?:[ \-]?[0-9]){19}(?![A-Za-z0-9])", re.I
)

# Mobile numbers start with 5x; landlines use area codes 2, 3, 4, 6, 7, 9.
# The seven subscriber digits are accepted in the groupings people use:
# 1234567, 123 4567, 12 34 567 and 123 45 67.
_PREFIX = r"(?P<p>5[0-9]|[234679])"
_SUBSCRIBER = (
    rf"(?:[0-9]{{3}}{_SEP}[0-9]{{4}}"
    rf"|[0-9]{{2}}{_SEP}[0-9]{{2}}{_SEP}[0-9]{{3}}"
    rf"|[0-9]{{3}}{_SEP}[0-9]{{2}}{_SEP}[0-9]{{2}})"
)
_PHONE_INTL_RE = re.compile(
    rf"(?<![0-9+])(?:\+|00)971{_SEP}(?:\(0\)|\(|0)?{_SEP}{_PREFIX}\)?"
    rf"{_SEP}{_SUBSCRIBER}{_NOT_NUM_AFTER}"
)
_PHONE_BARE_RE = re.compile(
    rf"{_NOT_NUM_BEFORE}{_NOT_CODE_BEFORE}971{_SEP}(?P<p>5[0-9]){_SEP}{_SUBSCRIBER}"
    rf"{_NOT_NUM_AFTER}{_NOT_CODE_AFTER}"
)
_PHONE_LOCAL_RE = re.compile(
    rf"{_NOT_NUM_BEFORE}{_NOT_CODE_BEFORE}\(?0{_PREFIX}\)?{_SEP}{_SUBSCRIBER}"
    rf"{_NOT_NUM_AFTER}{_NOT_CODE_AFTER}"
)

_GLUED_AREA_CODE = re.compile(r"0[0-9]{2,}[ \-.][0-9 \-.]*")

# Tax registration number: 15 digits starting with 100. No public checksum,
# so only the usual groupings are accepted: 3-4-4-4 and 4-4-4-3. Groups of
# three ("100 123 456 700 003") look like any list of numbers and are only
# accepted when a tax keyword precedes them.
_G = r"[ \-]?"
_TRN_RE = re.compile(
    rf"(?<![0-9])(?<![0-9][.,])(?:100{_G}[0-9]{{4}}{_G}[0-9]{{4}}{_G}[0-9]{{4}}"
    rf"|100[0-9][ \-][0-9]{{4}}[ \-][0-9]{{4}}[ \-][0-9]{{3}})(?![0-9])"
)
_TRN_LOOSE_RE = re.compile(
    r"(?<![0-9])100[ \-][0-9]{3}[ \-][0-9]{3}[ \-][0-9]{3}[ \-][0-9]{3}(?![0-9])"
)

_PO_BOX_RE = re.compile(
    r"(?<![A-Za-z])(?:P\.?[ ]?O\.?[ ]?B(?:ox)?\.?|Post(?:[ ]Office)?[ ]Box)"
    r"[ ]?(?:No\.?[ ]?)?[:#\-]?[ ]?[0-9]{1,6}(?![0-9])"
    r"|(?<![؀-ۿ])(?:ص[ ]?[./]?[ ]?ب[ ]?\.?|صندوق[ ]+(?:ال)?بريد)"
    r"[ ]?[:#\-]?[ ]?[0-9]{1,6}(?![0-9])",
    re.I,
)

# Keywords that raise a weak match's score when they appear just before it.
_CONTEXT: Dict[str, Tuple[str, ...]] = {
    PHONE: (
        "phone", "tel", "mobile", "mob", "call", "whatsapp", "contact", "cell", "fax",
        "هاتف", "تلفون", "تليفون", "موبايل", "جوال", "رقمي", "رقم", "اتصل", "واتساب", "واتس",
    ),
    TRN: (
        "trn", "tax registration", "tax reg", "vat", "tax number",
        "الرقم الضريبي", "رقم التسجيل الضريبي", "ضريب",
    ),
    EMIRATES_ID: ("emirates id", "eid", "id number", "identity", "الهوية", "هوية"),
    IBAN: ("iban", "account", "آيبان", "ايبان", "الحساب"),
}
_CONTEXT_WINDOW = 40
_CONTEXT_BOOST = 0.25
_CHECKSUM_SCORE = 0.95


def _has_context(etype: str, text: str, start: int) -> bool:
    window = text[max(0, start - _CONTEXT_WINDOW):start].lower()
    return any(w in window for w in _CONTEXT.get(etype, ()))


def _find_emirates_id(text: str, strict: bool) -> Iterable[Entity]:
    for m in _EID_RE.finditer(text):
        if emirates_id_valid(m.group(0)):
            yield Entity(EMIRATES_ID, m.start(), m.end(), m.group(0), _CHECKSUM_SCORE)
        elif not strict:
            yield Entity(EMIRATES_ID, m.start(), m.end(), m.group(0), 0.4)


def _find_iban(text: str, strict: bool) -> Iterable[Entity]:
    for m in _IBAN_RE.finditer(text):
        if iban_valid(m.group(0)):
            yield Entity(IBAN, m.start(), m.end(), m.group(0), _CHECKSUM_SCORE)
        elif not strict:
            yield Entity(IBAN, m.start(), m.end(), m.group(0), 0.4)


def _find_phone(text: str, strict: bool) -> Iterable[Entity]:
    for m in _PHONE_INTL_RE.finditer(text):
        yield Entity(PHONE, m.start(), m.end(), m.group(0), 0.85)
    for m in _PHONE_BARE_RE.finditer(text):
        yield Entity(PHONE, m.start(), m.end(), m.group(0), 0.6)
    for m in _PHONE_LOCAL_RE.finditer(text):
        mobile = m.group("p").startswith("5")
        if not mobile and _GLUED_AREA_CODE.fullmatch(m.group(0)):
            # "02110-1301" (US postal code) and "0308-06001" (coordinates):
            # a landline is written 02 110 1301 or 021101301, never with the
            # area code glued to a subscriber number that is itself split.
            continue
        # Local landlines are just nine digits, so they score lower.
        yield Entity(PHONE, m.start(), m.end(), m.group(0), 0.75 if mobile else 0.5)


def _find_trn(text: str, strict: bool) -> Iterable[Entity]:
    for m in _TRN_RE.finditer(text):
        yield Entity(TRN, m.start(), m.end(), m.group(0), 0.55)
    for m in _TRN_LOOSE_RE.finditer(text):
        if _has_context(TRN, text, m.start()):
            yield Entity(TRN, m.start(), m.end(), m.group(0), 0.55)


def _find_po_box(text: str, strict: bool) -> Iterable[Entity]:
    for m in _PO_BOX_RE.finditer(text):
        yield Entity(PO_BOX, m.start(), m.end(), m.group(0), 0.8)


def _find_mrz(text: str, strict: bool) -> Iterable[Entity]:
    for mrz in find_mrz(text):
        if mrz.valid:
            yield Entity(ID_MRZ, mrz.start, mrz.end, text[mrz.start:mrz.end], _CHECKSUM_SCORE)
        elif not strict:
            yield Entity(ID_MRZ, mrz.start, mrz.end, text[mrz.start:mrz.end], 0.4)


DETECTORS: Dict[str, Callable[[str, bool], Iterable[Entity]]] = {
    EMIRATES_ID: _find_emirates_id,
    IBAN: _find_iban,
    PHONE: _find_phone,
    TRN: _find_trn,
    PO_BOX: _find_po_box,
    ID_MRZ: _find_mrz,
}
ENTITY_TYPES: Tuple[str, ...] = tuple(DETECTORS)


def _with_context(ent: Entity, text: str) -> Entity:
    """Raise the score of a weak match that follows a relevant keyword."""
    if ent.score >= _CHECKSUM_SCORE or ent.score <= 0.4:
        return ent
    if _has_context(ent.type, text, ent.start):
        boosted = min(0.9, ent.score + _CONTEXT_BOOST)
        return Entity(ent.type, ent.start, ent.end, ent.text, round(boosted, 2))
    return ent


def _resolve_overlaps(found: List[Entity]) -> List[Entity]:
    """Keep the highest-scoring (then longest) entity where spans overlap."""
    kept: List[Entity] = []
    for ent in sorted(found, key=lambda e: (-e.score, -(e.end - e.start), e.start)):
        if all(ent.end <= k.start or ent.start >= k.end for k in kept):
            kept.append(ent)
    return sorted(kept, key=lambda e: e.start)


def detect(
    text: str,
    entities: Optional[Iterable[str]] = None,
    *,
    strict: bool = True,
    min_score: float = 0.0,
) -> List[Entity]:
    """Find UAE personal data in ``text``.

    ``entities`` limits detection to the given types (default: all).
    With ``strict=True`` candidates that fail their checksum are dropped;
    with ``strict=False`` they are returned with a low score, which suits
    redaction where a missed ID costs more than a false alarm.
    Offsets refer to the original, un-normalised text.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    wanted = list(entities) if entities is not None else list(DETECTORS)
    unknown = [e for e in wanted if e not in DETECTORS]
    if unknown:
        raise ValueError(f"Unknown entity types: {unknown}. Known: {list(DETECTORS)}")

    normalised = canonicalize_for_matching(text)
    found: List[Entity] = []
    for name in wanted:
        for ent in DETECTORS[name](normalised, strict):
            ent = _with_context(ent, normalised)
            if ent.score >= min_score:
                # Report the original characters, not the normalised copy.
                found.append(
                    Entity(ent.type, ent.start, ent.end, text[ent.start:ent.end], ent.score)
                )
    return _resolve_overlaps(found)
