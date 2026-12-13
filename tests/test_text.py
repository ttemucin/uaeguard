from uaeguard import code_switch_ratio, normalize, normalize_digits, script_spans


def labels(text):
    return [(s.text, s.label) for s in script_spans(text)]


def test_digits_preserve_length():
    src = "٠٥٠ ١٢٣ ۴۵۶۷"
    out = normalize_digits(src)
    assert out == "050 123 4567"
    assert len(out) == len(src)


def test_strips_diacritics_and_tatweel():
    assert normalize("مَرْحَبًا") == "مرحبا"
    assert normalize("مرحـــبا") == "مرحبا"


def test_unifies_alef_and_keyboard_variants():
    assert normalize("أحمد إبراهيم آمن") == "احمد ابراهيم امن"
    assert normalize("کیف") == "كيف"


def test_lossy_options_are_off_by_default():
    assert normalize("مدرسة على") == "مدرسة على"
    assert normalize("مدرسة على", ta_marbuta=True, alef_maqsura=True) == "مدرسه علي"


def test_elongation_reduced_but_numbers_kept():
    assert normalize("هههههههه") == "هه"
    assert normalize("sooooo good") == "soo good"
    assert normalize("1000000 درهم") == "1000000 درهم"


def test_whitespace_and_invisible_marks():
    assert normalize("  hello\u200f   world\u00a0 ") == "hello world"


def test_script_labels_mixed_sentence():
    assert labels("شو رايك نروح mall اليوم?") == [
        ("شو", "arabic"),
        ("رايك", "arabic"),
        ("نروح", "arabic"),
        ("mall", "latin"),
        ("اليوم?", "arabic"),
    ]


def test_arabizi_detected():
    got = dict(labels("7abibi sa7 3ala el mawdoo3"))
    assert got["7abibi"] == "arabizi"
    assert got["sa7"] == "arabizi"
    assert got["3ala"] == "arabizi"
    assert got["mawdoo3"] == "arabizi"
    assert got["el"] == "latin"


def test_english_tokens_with_digits_are_not_arabizi():
    got = dict(labels("the 2nd floor has 5G and a B2B desk, 3pm, mp3, 20kg"))
    for token in ("2nd", "5G", "B2B", "3pm,", "mp3,", "20kg"):
        assert got[token] == "latin", token


def test_numbers_and_offsets():
    spans = script_spans("pay 250 درهم")
    assert [s.label for s in spans] == ["latin", "number", "arabic"]
    assert "pay 250 درهم"[spans[2].start:spans[2].end] == "درهم"


def test_code_switch_ratio():
    assert code_switch_ratio("this is all english") == 0.0
    assert code_switch_ratio("كله عربي هنا") == 0.0
    assert code_switch_ratio("يلا let's go الحين") == 0.5
    assert code_switch_ratio("123 456") == 0.0
