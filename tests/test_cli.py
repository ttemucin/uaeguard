import io
import json
import sys

import pytest

from uaeguard.__main__ import main


class _Stdin:
    def __init__(self, data: bytes):
        self.buffer = io.BytesIO(data)


def run(monkeypatch, capfdbinary, argv, stdin=""):
    monkeypatch.setattr(sys, "stdin", _Stdin(stdin.encode("utf-8")))
    code = main(argv)
    out = capfdbinary.readouterr().out.decode("utf-8")
    return code, out


def test_redact_stdin(monkeypatch, capfdbinary):
    code, out = run(monkeypatch, capfdbinary, ["redact"], "اتصل ٠٥٠١٢٣٤٥٦٧ now")
    assert code == 0
    assert out == "اتصل <UAE_PHONE> now"


def test_redact_file_and_mode(tmp_path, monkeypatch, capfdbinary):
    f = tmp_path / "in.txt"
    f.write_text("call +971 50 123 4567", encoding="utf-8")
    code, out = run(monkeypatch, capfdbinary, ["redact", str(f), "--mode", "mask"])
    assert (code, out) == (0, "call +*** ** *** 4567")


def test_detect_json_and_exit_code(monkeypatch, capfdbinary):
    code, out = run(monkeypatch, capfdbinary, ["detect", "--json"], "P.O. Box 55 و 0501234567")
    rows = [json.loads(line) for line in out.splitlines()]
    assert code == 1
    assert [r["type"] for r in rows] == ["UAE_PO_BOX", "UAE_PHONE"]


def test_detect_clean_text_exits_zero(monkeypatch, capfdbinary):
    code, out = run(monkeypatch, capfdbinary, ["detect"], "nothing here")
    assert (code, out) == (0, "")


def test_entities_filter(monkeypatch, capfdbinary):
    code, out = run(
        monkeypatch, capfdbinary, ["redact", "--entities", "UAE_PO_BOX"], "PO Box 5, 0501234567"
    )
    assert out == "<UAE_PO_BOX>, 0501234567"


def test_missing_file(monkeypatch, capfdbinary):
    assert main(["redact", "/no/such/file.txt"]) == 2


def test_bad_entity_rejected(monkeypatch, capfdbinary):
    with pytest.raises(SystemExit):
        main(["detect", "--entities", "NOPE"])
