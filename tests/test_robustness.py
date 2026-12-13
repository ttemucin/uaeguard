"""Randomised checks: the library must never crash, never report bad
offsets, and never leave a detectable value behind after redaction."""

import random
import time

from uaeguard import detect, normalize, redact, script_spans

from conftest import VALID_IBAN, make_emirates_id, make_mrz

ALPHABET = (
    "0123456789٠١٢٣٤٥٦٧٨٩۰۱۲۳ +-().,:/#<\n\t"
    "AEILRabcxyzPOBox"
    "ابتثصبهويةرقم"
    "\u200f\u0640\u064e😀é"
)


def random_text(rng, n):
    return "".join(rng.choice(ALPHABET) for _ in range(n))


def test_random_input_never_crashes_and_offsets_hold():
    rng = random.Random(20261213)
    for _ in range(3000):
        text = random_text(rng, rng.randint(0, 120))
        for strict in (True, False):
            ents = detect(text, strict=strict)
            last_end = 0
            for e in ents:
                assert 0 <= e.start < e.end <= len(text)
                assert text[e.start:e.end] == e.text
                assert e.start >= last_end, "entities must not overlap"
                assert 0.0 < e.score <= 1.0
                last_end = e.end
        normalize(text)
        script_spans(text)
        for mode in ("tag", "mask", "hash"):
            redact(text, mode=mode, salt="test-salt")


def test_tag_redaction_leaves_nothing_detectable():
    rng = random.Random(7)
    values = [
        lambda: make_emirates_id(rng.randint(1950, 2020), f"{rng.randint(0, 9999999):07d}"),
        lambda: VALID_IBAN,
        lambda: f"+971 5{rng.randint(0, 9)} {rng.randint(100, 999)} {rng.randint(1000, 9999)}",
        lambda: f"05{rng.randint(0, 9)}{rng.randint(1000000, 9999999)}",
        lambda: f"100{rng.randint(10**11, 10**12 - 1)}",
        lambda: f"P.O. Box {rng.randint(1, 99999)}",
        lambda: make_mrz(card=f"{rng.randint(10**8, 10**9 - 1)}"),
    ]
    for _ in range(500):
        parts = []
        for _ in range(rng.randint(1, 4)):
            parts.append(random_text(rng, rng.randint(0, 15)).replace("<", " "))
            parts.append(" " + rng.choice(values)() + " ")
        text = "".join(parts)
        out = redact(text).text
        assert detect(out, strict=False) == [], (text, out)


def test_embedded_values_are_always_found():
    rng = random.Random(99)
    for _ in range(300):
        eid = make_emirates_id(rng.randint(1950, 2020), f"{rng.randint(0, 9999999):07d}")
        text = f"كلام عادي {eid} and words"
        assert [e.text for e in detect(text)] == [eid]


def test_long_adversarial_inputs_are_fast():
    cases = [
        "784" * 20000,
        "0" * 60000,
        "AE" + "0 " * 30000,
        "+971 " * 15000,
        "P.O. Box " * 8000,
        "ILARE" + "<" * 60000,
        "I<ARE" + "A" * 30 + "<" * 50000,
        "ص.ب " * 15000,
        ("05 " * 4 + "\n") * 6000,
    ]
    for text in cases:
        start = time.perf_counter()
        detect(text, strict=False)
        redact(text)
        normalize(text)
        assert time.perf_counter() - start < 2.0, text[:20]


def test_megabyte_of_ordinary_text():
    chunk = "Meeting at 10:30 in Dubai Marina. الاجتماع الساعة ١٠ في المارينا. Ref 2024-0098. "
    text = chunk * 13000
    assert len(text) > 1_000_000
    start = time.perf_counter()
    assert detect(text) == []
    assert time.perf_counter() - start < 5.0
