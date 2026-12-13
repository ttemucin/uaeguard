"""Token-level script tagging for Arabic-English code-switched text.

This is a rule-based baseline. It labels each token as:

* ``arabic``  - written in Arabic script
* ``latin``   - written in Latin script (usually English)
* ``arabizi`` - Arabic written in Latin letters with digit substitutes,
  e.g. "7abibi", "3ala", "sa7"
* ``number`` / ``other``

Arabizi without digits ("habibi") is indistinguishable from English by
rules alone and is labelled ``latin``; that case needs the trained
dialect model planned for a later release.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

_TOKEN = re.compile(r"\S+")
_ARABIC = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]")
_LATIN = re.compile(r"[A-Za-z]")
# Digits used as letters in Arabizi: 2=ء 3=ع 5=خ 6=ط 7=ح 8=ق 9=ص
_ARABIZI = re.compile(r"^(?=.*[A-Za-z])(?=.*[235679])[A-Za-z235679']+$")
_NUMBER = re.compile(r"^[\d٠-٩.,:/%+\-]+$")
_EDGE_PUNCT = ".,;:!?\"'()[]{}«»،؛؟…"

# Latin tokens with digits that are not Arabizi.
_NOT_ARABIZI = re.compile(
    r"^(?:\d+(?:st|nd|rd|th|k|m|bn|kg|km|cm|mm|gb|mb|tb|am|pm|x|d|g|h|s)"
    r"|mp[34]|b2[bc]|p2p|2fa|web3|covid19|[vV]\d+)$",
    re.IGNORECASE,
)
# Codes such as B2B, G20, A380: Arabizi is almost never written in capitals.
_UPPER_CODE = re.compile(r"^[A-Z0-9]+$")


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    text: str
    label: str


def _label(token: str) -> str:
    core = token.strip(_EDGE_PUNCT)
    if not core:
        return "other"
    if _NUMBER.match(core) and re.search(r"[\d٠-٩]", core):
        return "number"
    has_ar = bool(_ARABIC.search(core))
    has_lat = bool(_LATIN.search(core))
    if has_ar and not has_lat:
        return "arabic"
    if has_lat and not has_ar:
        if (
            _ARABIZI.match(core)
            and not _NOT_ARABIZI.match(core)
            and not _UPPER_CODE.match(core)
        ):
            return "arabizi"
        return "latin"
    if has_ar and has_lat:
        return "mixed"
    return "other"


def script_spans(text: str) -> List[Span]:
    """Label every whitespace-separated token with its script."""
    return [
        Span(m.start(), m.end(), m.group(0), _label(m.group(0)))
        for m in _TOKEN.finditer(text)
    ]


def code_switch_ratio(text: str) -> float:
    """Share of word tokens that are not in the majority script.

    0.0 means monolingual; values near 0.5 mean heavy mixing. Arabizi
    counts as Arabic for this purpose.
    """
    arabic = latin = 0
    for span in script_spans(text):
        if span.label in ("arabic", "arabizi"):
            arabic += 1
        elif span.label == "latin":
            latin += 1
    total = arabic + latin
    if total == 0:
        return 0.0
    return min(arabic, latin) / total
