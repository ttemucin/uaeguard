import pytest

from uaeguard import ENTITY_TYPES, detect, redact
from uaeguard.guard.detectors import PHONE, PO_BOX, TRN


def found(text, **kw):
    return [(e.type, e.text) for e in detect(text, **kw)]


def score(text, etype):
    return next(e.score for e in detect(text) if e.type == etype)


def test_entity_types_listed():
    assert set(ENTITY_TYPES) == {
        "UAE_EMIRATES_ID", "UAE_IBAN", "UAE_PHONE", "UAE_TRN", "UAE_PO_BOX", "UAE_ID_MRZ"
    }


@pytest.mark.parametrize(
    "trn", ["100123456700003", "100-1234-5670-0003", "100 1234 5670 0003", "١٠٠١٢٣٤٥٦٧٠٠٠٠٣"]
)
def test_trn_formats(trn):
    assert found(f"TRN: {trn}") == [(TRN, trn)]


def test_trn_context_raises_score():
    plain = score("ref 100123456700003", TRN)
    english = score("Tax Registration Number 100123456700003", TRN)
    arabic = score("الرقم الضريبي 100123456700003", TRN)
    assert plain < 0.6 < english
    assert arabic == english


def test_trn_needs_exactly_fifteen_digits():
    assert found("1001234567000") == []
    assert found("1001234567000031") == []
    assert found("200123456700003") == []


@pytest.mark.parametrize(
    "box",
    [
        "P.O. Box 12345", "PO Box 500", "P.O.Box 7", "po box: 123456", "P O Box No. 4321",
        "ص.ب 12345", "ص. ب. 999", "ص ب 4567", "صندوق بريد 12345", "صندوق البريد: 88", "ص.ب ١٢٣٤٥",
    ],
)
def test_po_box_formats(box):
    assert found(f"Address: {box}, Dubai") == [(PO_BOX, box)]


def test_po_box_lookalikes_ignored():
    assert found("the inbox 12345 and a shoebox 99") == []
    assert found("PO number 12345") == []


def test_phone_without_plus_sign():
    assert found("whatsapp 971501234567") == [(PHONE, "971501234567")]
    assert found("order 9715012345678") == []


def test_phone_context_raises_landline_score():
    assert score("04 123 4567", PHONE) == 0.5
    assert score("Tel: 04 123 4567", PHONE) == 0.75
    assert score("هاتف 04 123 4567", PHONE) == 0.75


def test_min_score_filters_weak_matches():
    text = "figure 04 123 4567 and mobile +971 50 123 4567"
    assert [e.text for e in detect(text, min_score=0.7)] == ["+971 50 123 4567"]


@pytest.mark.parametrize(
    "text",
    [
        "pi is 3.0501234567",
        "total 1,0501234567 units",
        "version 0501234567.5",
        "2024-05-01 12:30:45",
        "invoice INV-2024-000123",
        "coordinates 25.2048, 55.2708",
        "AED 1,250,000.00",
        "card 4111 1111 1111 1111",
    ],
)
def test_numeric_lookalikes_are_not_phones(text):
    assert PHONE not in [e.type for e in detect(text)]


def test_redact_everything_in_a_business_message():
    text = (
        "Invoice from Example LLC, TRN 100123456700003, P.O. Box 12345 Dubai. "
        "Call 04 123 4567 or +971 50 123 4567."
    )
    out = redact(text).text
    assert out == (
        "Invoice from Example LLC, TRN <UAE_TRN>, <UAE_PO_BOX> Dubai. "
        "Call <UAE_PHONE> or <UAE_PHONE>."
    )


def test_detect_rejects_non_string():
    with pytest.raises(TypeError):
        detect(b"0501234567")
