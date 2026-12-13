"""Machine-readable zone (MRZ) of the UAE identity card.

The back of the card carries three 30-character lines in the ICAO 9303
"TD1" layout::

    ILARE<card no. 9><c><Emirates ID 15>
    <birth YYMMDD><c><sex><expiry YYMMDD><c><nationality 3><filler 11><c>
    SURNAME<<GIVEN<NAMES<<<<<<<<<<<

``<c>`` marks a check digit computed with the ICAO 7-3-1 weighting. The
Emirates ID sits in the optional-data field of line 1, directly after the
card number's check digit, which is why a plain ID pattern misses it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, Iterator, Optional

_WEIGHTS = (7, 3, 1)


def icao_check_digit(value: str) -> int:
    """ICAO 9303 check digit: digits as-is, A-Z as 10-35, '<' as 0."""
    total = 0
    for i, ch in enumerate(value):
        if ch.isdigit():
            v = int(ch)
        elif "A" <= ch <= "Z":
            v = ord(ch) - 55
        elif ch == "<":
            v = 0
        else:
            raise ValueError(f"Invalid MRZ character: {ch!r}")
        total += v * _WEIGHTS[i % 3]
    return total % 10


_L1 = r"I[A-Z<]ARE(?P<card>[A-Z0-9<]{9})(?P<card_cd>[0-9])(?P<id>[0-9]{15})"
_L2 = (
    r"(?P<dob>[0-9]{6})(?P<dob_cd>[0-9])(?P<sex>[MF<])(?P<exp>[0-9]{6})(?P<exp_cd>[0-9])"
    r"(?P<nat>[A-Z<]{3})(?P<opt>[A-Z0-9<]{11})(?P<comp>[0-9])"
)
_L3 = r"(?P<names>(?=[A-Z<]*<<)[A-Z][A-Z<]{4,29})"

# Line 1 alone is enough to expose the ID, so lines 2 and 3 are optional.
MRZ_RE = re.compile(
    r"(?<![A-Z0-9<])" + _L1 + r"(?:\s*" + _L2 + r"(?:\s*" + _L3 + r")?)?(?![A-Z0-9<])"
)


def _luhn(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
    return total % 10 == 0


def _to_date(yymmdd: str, *, future: bool) -> Optional[date]:
    """Expand a two-digit year. Expiry dates are read as 20xx; birth dates
    are read as 20xx only if that is not in the future."""
    yy, mm, dd = int(yymmdd[:2]), int(yymmdd[2:4]), int(yymmdd[4:])
    year = 2000 + yy
    if not future and year > date.today().year:
        year -= 100
    try:
        return date(year, mm, dd)
    except ValueError:
        return None


@dataclass(frozen=True)
class EmiratesIDMRZ:
    """Fields read from an identity card MRZ.

    ``checks`` maps each check to True/False; ``valid`` is True only when
    every check that could be evaluated has passed.
    """

    card_number: str
    id_number: str
    date_of_birth: Optional[date] = None
    sex: Optional[str] = None
    expiry_date: Optional[date] = None
    nationality: Optional[str] = None
    surname: Optional[str] = None
    given_names: Optional[str] = None
    checks: Dict[str, bool] = field(default_factory=dict)
    start: int = 0
    end: int = 0

    @property
    def valid(self) -> bool:
        return all(self.checks.values())

    @property
    def id_number_formatted(self) -> str:
        d = self.id_number
        return f"{d[:3]}-{d[3:7]}-{d[7:14]}-{d[14]}"


def _build(m: "re.Match[str]") -> EmiratesIDMRZ:
    g = m.groupdict()
    checks = {
        "card_number": icao_check_digit(g["card"]) == int(g["card_cd"]),
        "id_number": g["id"].startswith("784") and _luhn(g["id"]),
    }
    kwargs: dict = {}
    if g["dob"] is not None:
        checks["date_of_birth"] = icao_check_digit(g["dob"]) == int(g["dob_cd"])
        checks["expiry_date"] = icao_check_digit(g["exp"]) == int(g["exp_cd"])
        line1_tail = g["card"] + g["card_cd"] + g["id"]
        composite = (
            line1_tail + g["dob"] + g["dob_cd"] + g["exp"] + g["exp_cd"] + g["opt"]
        )
        checks["composite"] = icao_check_digit(composite) == int(g["comp"])
        kwargs.update(
            date_of_birth=_to_date(g["dob"], future=False),
            expiry_date=_to_date(g["exp"], future=True),
            sex=None if g["sex"] == "<" else g["sex"],
            nationality=g["nat"].replace("<", "") or None,
        )
    if g["names"] is not None:
        surname, _, given = g["names"].partition("<<")
        kwargs.update(
            surname=surname.replace("<", " ").strip() or None,
            given_names=given.replace("<", " ").strip() or None,
        )
    return EmiratesIDMRZ(
        card_number=g["card"].replace("<", ""),
        id_number=g["id"],
        checks=checks,
        start=m.start(),
        end=m.end(),
        **kwargs,
    )


def find_mrz(text: str) -> Iterator[EmiratesIDMRZ]:
    """Yield every identity-card MRZ found in ``text``."""
    for m in MRZ_RE.finditer(text):
        yield _build(m)


def parse_mrz(text: str) -> Optional[EmiratesIDMRZ]:
    """Return the first identity-card MRZ in ``text``, or None."""
    return next(find_mrz(text), None)
