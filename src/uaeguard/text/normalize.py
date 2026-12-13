"""Arabic text normalisation tuned for Gulf social and chat text.

Every step is optional so callers can keep what their model needs.
``normalize_digits`` maps one character to one character, so character
offsets stay valid after it runs. The other steps may shorten the text.
"""

from __future__ import annotations

import re

# Arabic-Indic (U+0660-0669) and Eastern Arabic-Indic (U+06F0-06F9) digits.
_DIGIT_MAP = {0x0660 + i: str(i) for i in range(10)}
_DIGIT_MAP.update({0x06F0 + i: str(i) for i in range(10)})

# Look-alike characters folded before pattern matching. Every entry maps one
# character to one character, so offsets are unchanged.
_MATCH_MAP = dict(_DIGIT_MAP)
_MATCH_MAP.update({0xFF10 + i: str(i) for i in range(10)})  # fullwidth digits
for _cp in (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2015, 0x2212, 0xFE58, 0xFE63, 0xFF0D):
    _MATCH_MAP[_cp] = "-"  # hyphens and dashes
for _cp in (0x00A0, 0x1680, 0x202F, 0x205F, 0x3000, *range(0x2000, 0x200B)):
    _MATCH_MAP[_cp] = " "  # no-break and typographic spaces
for _cp in (*range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2066, 0x206A), 0xFEFF):
    _MATCH_MAP[_cp] = " "  # zero-width and bidi control characters

# Tashkeel, superscript alef and Quranic annotation marks.
_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_TATWEEL = "\u0640"
_ALEF_VARIANTS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا"})
# Persian/Urdu letter forms that Gulf keyboards often produce.
_GULF_KEYBOARD = str.maketrans({"ک": "ك", "ی": "ي", "ہ": "ه"})
# Three or more of the same character: "هههههه", "soooo".
_ELONGATION = re.compile(r"(.)\1{2,}", re.DOTALL)
_SPACES = re.compile(r"[ \t\u00A0\u200B-\u200F\u202A-\u202E]+")


def normalize_digits(text: str) -> str:
    """Convert Arabic-Indic digits to ASCII digits. Length is preserved."""
    return text.translate(_DIGIT_MAP)


def canonicalize_for_matching(text: str) -> str:
    """Fold digits, dashes, odd spaces and invisible marks to ASCII forms.

    Used by the detectors so that "+971\u201150\u2011123\u20114567" or a
    number wrapped in right-to-left marks is still recognised. Length is
    preserved, so offsets in the result are valid for the original text.
    """
    return text.translate(_MATCH_MAP)


def normalize(
    text: str,
    *,
    digits: bool = True,
    diacritics: bool = True,
    tatweel: bool = True,
    alef: bool = True,
    keyboard_variants: bool = True,
    alef_maqsura: bool = False,
    ta_marbuta: bool = False,
    elongation: bool = True,
    whitespace: bool = True,
) -> str:
    """Normalise Arabic and mixed Arabic-English text.

    ``alef_maqsura`` (ى to ي) and ``ta_marbuta`` (ة to ه) are off by default
    because they lose information; turn them on for search or matching.
    ``elongation`` reduces runs of three or more identical characters to two,
    which keeps the emphasis signal while shrinking the vocabulary.
    """
    if digits:
        text = normalize_digits(text)
    if diacritics:
        text = _DIACRITICS.sub("", text)
    if tatweel:
        text = text.replace(_TATWEEL, "")
    if alef:
        text = text.translate(_ALEF_VARIANTS)
    if keyboard_variants:
        text = text.translate(_GULF_KEYBOARD)
    if alef_maqsura:
        text = text.replace("ى", "ي")
    if ta_marbuta:
        text = text.replace("ة", "ه")
    if elongation:
        # Digits are left alone: "1000000" must stay intact.
        text = _ELONGATION.sub(
            lambda m: m.group(0) if m.group(1).isdigit() else m.group(1) * 2, text
        )
    if whitespace:
        text = _SPACES.sub(" ", text).strip()
    return text
