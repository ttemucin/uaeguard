import pytest

from uaeguard import detect
from uaeguard.guard.detectors import (
    EMIRATES_ID,
    IBAN,
    PHONE,
    emirates_id_valid,
    iban_valid,
    luhn_valid,
)

from conftest import VALID_IBAN, make_emirates_id


def types(text, **kw):
    return [e.type for e in detect(text, **kw)]


# ---- validators -----------------------------------------------------------

def test_luhn_known_values():
    assert luhn_valid("79927398713")
    assert not luhn_valid("79927398710")
    assert not luhn_valid("12a4")


def test_emirates_id_valid(eid, eid_dashed):
    assert emirates_id_valid(eid)
    assert emirates_id_valid(eid_dashed)


def test_emirates_id_rejects_bad_check_digit(eid):
    bad = eid[:-1] + str((int(eid[-1]) + 1) % 10)
    assert not emirates_id_valid(bad)


def test_emirates_id_rejects_wrong_country_and_length(eid):
    assert not emirates_id_valid("785" + eid[3:])
    assert not emirates_id_valid(eid[:-1])


def test_iban_valid():
    assert iban_valid(VALID_IBAN)
    assert iban_valid("AE07 0331 2345 6789 0123 456")
    assert iban_valid(VALID_IBAN.lower())


def test_iban_rejects_bad_checksum_and_other_countries():
    assert not iban_valid("AE080331234567890123456")
    assert not iban_valid("GB82WEST12345698765432")
    assert not iban_valid(VALID_IBAN[:-1])


# ---- detection ------------------------------------------------------------

def test_detects_emirates_id_in_english(eid_dashed):
    found = detect(f"My Emirates ID is {eid_dashed}, thanks.")
    assert [e.type for e in found] == [EMIRATES_ID]
    assert found[0].text == eid_dashed


def test_detects_emirates_id_in_arabic_with_arabic_digits(eid):
    arabic = eid.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    text = f"رقم الهوية {arabic} لو سمحت"
    found = detect(text)
    assert [e.type for e in found] == [EMIRATES_ID]
    # Offsets and text refer to the original string.
    assert found[0].text == arabic
    assert text[found[0].start:found[0].end] == arabic


def test_strict_drops_bad_emirates_id_but_lenient_keeps_it(eid):
    bad = eid[:-1] + str((int(eid[-1]) + 1) % 10)
    assert EMIRATES_ID not in types(f"id {bad}")
    lenient = detect(f"id {bad}", strict=False)
    assert lenient[0].type == EMIRATES_ID and lenient[0].score < 0.5


def test_detects_iban_with_and_without_spaces():
    assert types(f"IBAN: {VALID_IBAN}") == [IBAN]
    assert types("transfer to AE07 0331 2345 6789 0123 456 today") == [IBAN]


def test_iban_not_reported_as_phone():
    found = detect("AE07 0331 2345 6789 0123 456")
    assert [e.type for e in found] == [IBAN]


@pytest.mark.parametrize(
    "number",
    [
        "+971501234567",
        "+971 50 123 4567",
        "+971-55-123-4567",
        "00971 4 123 4567",
        "+971 (0) 50 123 4567",
        "0501234567",
        "050 123 4567",
        "04 123 4567",
        "٠٥٠١٢٣٤٥٦٧",
    ],
)
def test_detects_phone_formats(number):
    found = detect(f"call {number} now")
    assert [e.type for e in found] == [PHONE]
    assert found[0].text == number


@pytest.mark.parametrize(
    "text",
    [
        "order 1234567890 shipped",       # no leading 0 / country code
        "+44 20 7946 0958",               # UK number
        "+971 1 123 4567",                # 1 is not a UAE area code
        "ref 05012345678",                # too long
        "price is 0501 dirhams",          # too short
    ],
)
def test_ignores_non_uae_phone_lookalikes(text):
    assert PHONE not in types(text)


def test_emirates_id_digits_not_reported_as_phone(eid):
    assert types(f"ID {eid}") == [EMIRATES_ID]


def test_multiple_entities_in_mixed_text(eid_dashed):
    text = f"هلا، my ID {eid_dashed} و رقمي 050 123 4567 and IBAN {VALID_IBAN}"
    assert types(text) == [EMIRATES_ID, PHONE, IBAN]


def test_entity_filter_and_unknown_type(eid):
    text = f"{eid} 0501234567"
    assert types(text, entities=[PHONE]) == [PHONE]
    with pytest.raises(ValueError):
        detect(text, entities=["NOPE"])


def test_clean_text_has_no_entities():
    assert detect("The meeting is at 10:30 in Dubai Marina, tower 3.") == []


def test_generated_ids_all_validate():
    for year in (1975, 1990, 2004):
        for serial in ("0000001", "7654321", "9999999"):
            assert emirates_id_valid(make_emirates_id(year, serial))
