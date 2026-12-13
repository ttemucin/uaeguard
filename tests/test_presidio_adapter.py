import pytest

pytest.importorskip("presidio_analyzer")

from presidio_analyzer import RecognizerRegistry  # noqa: E402

from uaeguard.guard.presidio import UAERecognizer, register  # noqa: E402

from conftest import make_emirates_id  # noqa: E402


def test_recognizer_returns_presidio_results():
    eid = make_emirates_id()
    text = f"ID {eid} call 0501234567"
    results = UAERecognizer("en").analyze(text, [])
    assert [(r.entity_type, text[r.start:r.end]) for r in results] == [
        ("UAE_EMIRATES_ID", eid),
        ("UAE_PHONE", "0501234567"),
    ]


def test_recognizer_respects_requested_entities():
    rec = UAERecognizer("en")
    assert [r.entity_type for r in rec.analyze("0501234567", ["UAE_PHONE"])] == ["UAE_PHONE"]
    assert rec.analyze("0501234567", ["PERSON"]) == []


def test_register_adds_one_recognizer_per_language():
    class Analyzer:
        registry = RecognizerRegistry()

    register(Analyzer, languages=("en", "ar"))
    names = [r.name for r in Analyzer.registry.recognizers]
    assert names == ["UAERecognizer_en", "UAERecognizer_ar"]
