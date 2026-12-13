"""Replace detected personal data before text leaves your system."""

from __future__ import annotations

import hashlib
import hmac
import re
import warnings
from dataclasses import dataclass
from typing import Iterable, List, Optional

from ..text.normalize import canonicalize_for_matching
from .detectors import ID_MRZ, PHONE, PO_BOX, Entity, detect

MODES = ("tag", "mask", "hash")


@dataclass(frozen=True)
class RedactionResult:
    text: str
    entities: List[Entity]

    @property
    def counts(self) -> dict:
        out: dict = {}
        for ent in self.entities:
            out[ent.type] = out.get(ent.type, 0) + 1
        return out


def canonical_value(ent: Entity) -> str:
    """The value with formatting removed, so that every way of writing the
    same number gives the same pseudonym: "+971 50 123 4567", "0501234567"
    and "٠٥٠١٢٣٤٥٦٧" all become "501234567".
    """
    text = canonicalize_for_matching(ent.text)
    value = "".join(c for c in text if c.isalnum()).upper()
    if ent.type == PHONE:
        value = re.sub(r"^(?:00971|971)", "", value)
        value = value.lstrip("0")
    return value


def _replacement(ent: Entity, mode: str, salt: str, keep_last: int) -> str:
    if mode == "tag":
        return f"<{ent.type}>"
    if mode == "mask":
        if ent.type == PO_BOX:
            # Keep the label, hide the number.
            return re.sub(r"[0-9\u0660-\u0669\u06F0-\u06F9]", "*", ent.text)
        if ent.type == ID_MRZ:
            keep_last = 0  # the last characters are part of the holder's name
        chars = list(ent.text)
        alnum = [i for i, c in enumerate(chars) if c.isalnum()]
        hide = alnum[:-keep_last] if keep_last > 0 else alnum
        for i in hide:
            chars[i] = "*"
        return "".join(chars)
    # "hash": a stable pseudonym, so the same value maps to the same token
    # and records can still be joined without exposing the value.
    digest = hmac.new(
        salt.encode("utf-8"), canonical_value(ent).encode("utf-8"), hashlib.sha256
    ).hexdigest()[:16]
    return f"<{ent.type}:{digest}>"


def redact(
    text: str,
    entities: Optional[Iterable[str]] = None,
    *,
    mode: str = "tag",
    strict: bool = False,
    salt: str = "",
    keep_last: int = 4,
) -> RedactionResult:
    """Detect and replace UAE personal data.

    Modes: ``tag`` gives ``<UAE_PHONE>``; ``mask`` gives ``*********4567``;
    ``hash`` gives a salted pseudonym. ``strict`` defaults to False here so
    that near-miss values (wrong check digit, typo) are still removed.
    Set a secret ``salt`` when using ``hash``: phone numbers and IDs have
    few possible values and unsalted hashes can be reversed by brute force.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if keep_last < 0:
        raise ValueError("keep_last must be zero or positive")
    if mode == "hash" and not salt:
        warnings.warn(
            "redact(mode='hash') without a salt: these pseudonyms can be reversed "
            "by trying every possible value. Pass a long secret salt.",
            stacklevel=2,
        )
    found = detect(text, entities, strict=strict)
    out = text
    for ent in sorted(found, key=lambda e: e.start, reverse=True):
        out = out[: ent.start] + _replacement(ent, mode, salt, keep_last) + out[ent.end :]
    return RedactionResult(out, found)
