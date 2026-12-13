import json

import pytest

from uaeguard import AuditLog, Policy, PolicyViolation, detect, redact

from conftest import VALID_IBAN


def test_tag_mode(eid_dashed):
    result = redact(f"ID {eid_dashed}, phone 0501234567")
    assert result.text == "ID <UAE_EMIRATES_ID>, phone <UAE_PHONE>"
    assert result.counts == {"UAE_EMIRATES_ID": 1, "UAE_PHONE": 1}


def test_mask_mode_keeps_last_four_and_separators():
    result = redact("call +971 50 123 4567", mode="mask")
    assert result.text == "call +*** ** *** 4567"


def test_mask_mode_keep_none():
    assert redact("0501234567", mode="mask", keep_last=0).text == "**********"


def test_hash_mode_is_stable_across_formats_and_salted():
    a = redact(VALID_IBAN, mode="hash", salt="s1").text
    b = redact("AE07 0331 2345 6789 0123 456", mode="hash", salt="s1").text
    c = redact(VALID_IBAN, mode="hash", salt="s2").text
    assert a == b
    assert a != c
    assert VALID_IBAN not in a


def test_redact_is_lenient_by_default(eid):
    bad = eid[:-1] + str((int(eid[-1]) + 1) % 10)
    assert redact(f"id {bad}").text == "id <UAE_EMIRATES_ID>"


def test_redact_rejects_unknown_mode():
    with pytest.raises(ValueError):
        redact("x", mode="nope")


def test_redacted_text_has_nothing_left_to_detect(eid_dashed):
    text = f"{eid_dashed} | 0501234567 | {VALID_IBAN}"
    assert detect(redact(text).text, strict=False) == []


def test_audit_log_chain_and_no_raw_text(tmp_path, eid):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(str(path))
    text = f"ID {eid}"
    log.record("send", text=text, entities=detect(text), destination="llm", region="me-central-1")
    log.record("send", text="hello", destination="llm", region="me-central-1")
    assert log.verify()
    raw = path.read_text(encoding="utf-8")
    assert eid not in raw
    first = json.loads(raw.splitlines()[0])
    assert first["entity_counts"] == {"UAE_EMIRATES_ID": 1}


def test_audit_log_detects_tampering(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(str(path))
    for i in range(3):
        log.record("send", text=f"msg {i}", destination="llm")
    lines = path.read_text(encoding="utf-8").splitlines()

    edited = json.loads(lines[1])
    edited["destination"] = "elsewhere"
    path.write_text("\n".join([lines[0], json.dumps(edited), lines[2]]) + "\n", encoding="utf-8")
    assert not AuditLog(str(path)).verify()

    path.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")
    assert not AuditLog(str(path)).verify()


def test_audit_log_resumes_chain_after_reopen(tmp_path):
    path = str(tmp_path / "audit.jsonl")
    AuditLog(path).record("send", text="a")
    log = AuditLog(path)
    log.record("send", text="b")
    assert log.verify()


def test_policy_redacts_and_logs(tmp_path):
    log = AuditLog(str(tmp_path / "audit.jsonl"))
    policy = Policy()
    result = policy.apply("call 0501234567", destination="llm", region="me-central-1", audit=log)
    assert result.text == "call <UAE_PHONE>"
    assert log.verify()


def test_policy_blocks_out_of_region_when_configured(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(str(path))
    policy = Policy(allow_redacted_anywhere=False)
    with pytest.raises(PolicyViolation):
        policy.apply("call 0501234567", destination="llm", region="us-east-1", audit=log)
    assert json.loads(path.read_text(encoding="utf-8"))["action"] == "blocked"


def test_policy_allows_redacted_text_out_of_region_by_default():
    result = Policy().apply("call 0501234567", destination="llm", region="us-east-1")
    assert "0501234567" not in result.text


def test_audit_log_is_thread_safe(tmp_path):
    import threading

    log = AuditLog(tmp_path / "audit.jsonl")
    threads = [
        threading.Thread(target=lambda: [log.record("send", text="x") for _ in range(50)])
        for _ in range(8)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert log.verify()
    assert len((tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()) == 400


def test_audit_verify_fails_on_garbage_line(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    log.record("send", text="a")
    with open(path, "a", encoding="utf-8") as fh:
        fh.write("not json\n")
    assert not log.verify()


def test_hash_is_the_same_for_every_way_of_writing_a_phone():
    forms = ["+971 50 123 4567", "00971501234567", "0501234567", "050-123-4567",
             "971501234567", "٠٥٠١٢٣٤٥٦٧", "+971 (0) 50 123 4567"]
    tokens = {redact(f, mode="hash", salt="k").text for f in forms}
    assert len(tokens) == 1
    assert redact("0501234568", mode="hash", salt="k").text not in tokens


def test_hash_is_the_same_for_every_way_of_writing_an_id(eid, eid_dashed):
    arabic = eid.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    tokens = {redact(f, mode="hash", salt="k").text for f in (eid, eid_dashed, arabic)}
    assert len(tokens) == 1


def test_mask_po_box_keeps_label_and_mrz_hides_everything(mrz):
    assert redact("P.O. Box 12345", mode="mask").text == "P.O. Box *****"
    assert redact("ص.ب ١٢٣٤٥", mode="mask").text == "ص.ب *****"
    masked = redact(mrz, mode="mask").text
    assert not any(c.isalnum() for c in masked)


def test_negative_keep_last_rejected():
    with pytest.raises(ValueError):
        redact("0501234567", mode="mask", keep_last=-1)


def test_hash_without_salt_warns():
    with pytest.warns(UserWarning, match="salt"):
        redact("0501234567", mode="hash")
