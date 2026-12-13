from datetime import date

import pytest

from uaeguard import detect, parse_mrz, redact
from uaeguard.guard.detectors import EMIRATES_ID, ID_MRZ
from uaeguard.guard.mrz import icao_check_digit

from conftest import make_emirates_id, make_mrz


def test_icao_check_digit_reference_values():
    # Worked examples from ICAO Doc 9303.
    assert icao_check_digit("520727") == 3
    assert icao_check_digit("AB2134<<<") == 5
    with pytest.raises(ValueError):
        icao_check_digit("ab")


def test_parse_full_mrz(mrz):
    parsed = parse_mrz(mrz)
    assert parsed is not None and parsed.valid
    assert parsed.card_number == "123456789"
    assert parsed.id_number == make_emirates_id()
    assert parsed.id_number_formatted.startswith("784-1990-1234567-")
    assert parsed.date_of_birth == date(1990, 1, 15)
    assert parsed.expiry_date == date(2030, 1, 14)
    assert parsed.sex == "F"
    assert parsed.nationality == "IND"
    assert parsed.surname == "EXAMPLE"
    assert parsed.given_names == "TEST PERSON"
    assert set(parsed.checks) == {
        "card_number", "id_number", "date_of_birth", "expiry_date", "composite"
    }


def test_parse_first_line_only(mrz):
    parsed = parse_mrz(mrz.splitlines()[0])
    assert parsed.valid
    assert parsed.date_of_birth is None and parsed.surname is None
    assert set(parsed.checks) == {"card_number", "id_number"}


def test_parse_lines_joined_or_spaced(mrz):
    assert parse_mrz(mrz.replace("\n", "")).valid
    assert parse_mrz(mrz.replace("\n", "  \r\n ")).surname == "EXAMPLE"


@pytest.mark.parametrize("line,pos", [(0, 8), (0, 20), (1, 2), (1, 10), (1, 29)])
def test_single_digit_error_is_caught(mrz, line, pos):
    lines = mrz.splitlines()
    ch = lines[line][pos]
    lines[line] = lines[line][:pos] + str((int(ch) + 1) % 10) + lines[line][pos + 1:]
    parsed = parse_mrz("\n".join(lines))
    assert parsed is not None and not parsed.valid


def test_birth_year_in_this_century():
    parsed = parse_mrz(make_mrz(year=2015, dob="150301"))
    assert parsed.valid and parsed.date_of_birth == date(2015, 3, 1)


def test_impossible_date_gives_none():
    parsed = parse_mrz(make_mrz(dob="901345"))
    assert parsed.date_of_birth is None


def test_no_mrz_in_ordinary_text():
    assert parse_mrz("SHARE PRICE OF ILARE CORP ROSE 12 PERCENT") is None
    assert parse_mrz("") is None


def test_detect_reports_mrz_as_one_entity(mrz):
    text = f"scan result:\n{mrz}\nend"
    found = detect(text)
    assert [e.type for e in found] == [ID_MRZ]
    assert found[0].text == mrz
    assert found[0].score == 0.95


def test_detect_strict_vs_lenient_on_bad_mrz(mrz):
    bad = mrz[:8] + str((int(mrz[8]) + 1) % 10) + mrz[9:]
    assert detect(bad) == []
    assert [e.type for e in detect(bad, strict=False)] == [ID_MRZ]


def test_redact_removes_id_name_and_dates(mrz):
    out = redact(f"back of card: {mrz}").text
    assert out == "back of card: <UAE_ID_MRZ>"
    assert make_emirates_id() not in out and "EXAMPLE" not in out


def test_plain_id_next_to_mrz_both_found(mrz):
    eid = make_emirates_id(1985, "7654321")
    types = [e.type for e in detect(f"ID {eid}\n{mrz}")]
    assert types == [EMIRATES_ID, ID_MRZ]
