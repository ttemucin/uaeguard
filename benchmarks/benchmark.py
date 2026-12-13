"""Synthetic benchmark for uaeguard, optionally compared with stock Presidio.

    python benchmarks/benchmark.py                 # uaeguard only
    python benchmarks/benchmark.py --presidio      # add the comparison
    python benchmarks/benchmark.py --dump data.jsonl

Everything is generated from a fixed seed; no real personal data is used.

Read the numbers with care. The templates were written by the authors of
the detectors, so recall here is an upper bound on real-world recall. The
benchmark is useful for catching regressions and for showing which entity
types a general-purpose tool does not cover; it does not prove accuracy
on real documents.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from uaeguard import ENTITY_TYPES, detect  # noqa: E402
from uaeguard.guard.mrz import icao_check_digit  # noqa: E402

ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


# ---------------------------------------------------------------- values --

def luhn_digit(body: str) -> str:
    total = 0
    for i, ch in enumerate(reversed(body + "0")):
        d = int(ch)
        if i % 2 == 1:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
    return str((10 - total % 10) % 10)


def gen_eid(rng, valid=True):
    body = f"784{rng.randint(1950, 2020)}{rng.randint(0, 9999999):07d}"
    check = luhn_digit(body)
    if not valid:
        check = str((int(check) + rng.randint(1, 9)) % 10)
    d = body + check
    style = rng.choice(["dash", "dash", "plain", "space"])
    if style == "dash":
        return f"{d[:3]}-{d[3:7]}-{d[7:14]}-{d[14]}"
    if style == "space":
        return f"{d[:3]} {d[3:7]} {d[7:14]} {d[14]}"
    return d


def gen_iban(rng, valid=True, country="AE"):
    bban = f"{rng.randint(0, 999):03d}{rng.randint(0, 10**16 - 1):016d}"
    numeric = "".join(str(int(c, 36)) for c in bban + country + "00")
    check = 98 - int(numeric) % 97
    if not valid:
        check = (check + rng.randint(1, 50)) % 97 or 1
    iban = f"{country}{check:02d}{bban}"
    if rng.random() < 0.5:
        iban = " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))
    return iban


def gen_phone(rng):
    mobile = rng.random() < 0.75
    prefix = "5" + rng.choice("0245678") if mobile else rng.choice("234679")
    a, b = f"{rng.randint(0, 999):03d}", f"{rng.randint(0, 9999):04d}"
    style = rng.choice(["intl", "intl_sp", "intl_dash", "00", "local", "local_sp", "bare"])
    if style == "bare" and not mobile:
        style = "local"
    return {
        "intl": f"+971{prefix}{a}{b}",
        "intl_sp": f"+971 {prefix} {a} {b}",
        "intl_dash": f"+971-{prefix}-{a}-{b}",
        "00": f"00971 {prefix} {a} {b}",
        "local": f"0{prefix}{a}{b}",
        "local_sp": f"0{prefix} {a} {b}",
        "bare": f"971{prefix}{a}{b}",
    }[style]


def gen_trn(rng):
    d = f"100{rng.randint(0, 10**12 - 1):012d}"
    return rng.choice([d, f"{d[:3]}-{d[3:7]}-{d[7:11]}-{d[11:]}"])


def gen_po_box(rng):
    n = rng.randint(1, 999999)
    return rng.choice(
        [f"P.O. Box {n}", f"PO Box {n}", f"P.O.Box {n}", f"ص.ب {n}", f"ص. ب. {n}", f"صندوق بريد {n}"]
    )


def gen_mrz(rng):
    card = f"{rng.randint(0, 10**9 - 1):09d}"
    year = rng.randint(1950, 2015)
    body = f"784{year}{rng.randint(0, 9999999):07d}"
    eid = body + luhn_digit(body)
    line1 = f"ILARE{card}{icao_check_digit(card)}{eid}"
    dob = f"{year % 100:02d}{rng.randint(1, 12):02d}{rng.randint(1, 28):02d}"
    exp = f"{rng.randint(27, 36):02d}{rng.randint(1, 12):02d}{rng.randint(1, 28):02d}"
    opt = "<" * 11
    body2 = f"{dob}{icao_check_digit(dob)}{rng.choice('MF')}{exp}{icao_check_digit(exp)}{rng.choice(['IND', 'PAK', 'EGY', 'GBR', 'PHL', 'ARE'])}{opt}"
    comp = icao_check_digit(line1[5:] + body2[0:7] + body2[8:15] + opt)
    names = f"{rng.choice(['SAMPLE', 'TESTER', 'EXAMPLE'])}<<{rng.choice(['ALPHA', 'BETA<GAMMA', 'DELTA'])}"
    return "\n".join((line1, body2 + str(comp), names.ljust(30, "<")))


GENERATORS = {
    "UAE_EMIRATES_ID": gen_eid,
    "UAE_IBAN": gen_iban,
    "UAE_PHONE": gen_phone,
    "UAE_TRN": gen_trn,
    "UAE_PO_BOX": gen_po_box,
    "UAE_ID_MRZ": gen_mrz,
}

# ------------------------------------------------------------- templates --

TEMPLATES = {
    "UAE_EMIRATES_ID": [
        "My Emirates ID is {v}.", "Please verify EID {v} before onboarding.",
        "رقم الهوية {v} لو سمحت", "هويتي الإماراتية رقم {v}",
        "يا أخي my ID {v} وايد مهم", "Customer (ID: {v}) requested a refund.",
        "{v}", "ID no {v}, expires next year",
    ],
    "UAE_IBAN": [
        "Please transfer to IBAN {v}.", "حول المبلغ على الحساب {v}",
        "Salary account: {v}", "IBAN: {v} (Emirates NBD)",
        "حسابي {v} please send اليوم", "{v}",
    ],
    "UAE_PHONE": [
        "Call me on {v}.", "رقمي {v} كلمني", "WhatsApp {v} anytime",
        "للتواصل: {v}", "Tel {v} / office", "موبايل: {v}",
        "you can reach the driver at {v} بعد المغرب", "{v}",
    ],
    "UAE_TRN": [
        "TRN: {v}", "Tax Registration Number {v}", "الرقم الضريبي {v}",
        "Supplier TRN {v} on the invoice", "VAT no. {v}",
    ],
    "UAE_PO_BOX": [
        "Address: {v}, Dubai, UAE", "العنوان: {v} أبوظبي", "Send documents to {v} Sharjah.",
        "{v}",
    ],
    "UAE_ID_MRZ": ["Card back:\n{v}\n", "{v}", "OCR output: {v}"],
}

NEGATIVES = [
    lambda r: f"Order {r.randint(10**9, 10**10 - 1)} has shipped.",
    lambda r: f"Call the UK office on +44 20 {r.randint(1000, 9999)} {r.randint(1000, 9999)}.",
    lambda r: f"US number +1 ({r.randint(200, 999)}) {r.randint(200, 999)}-{r.randint(1000, 9999)}",
    lambda r: f"Saudi mobile +966 5{r.randint(0, 9)} {r.randint(100, 999)} {r.randint(1000, 9999)}",
    lambda r: f"Card {r.randint(4000, 4999)} {r.randint(1000, 9999)} {r.randint(1000, 9999)} {r.randint(1000, 9999)}",
    lambda r: f"Invoice INV-{r.randint(2020, 2026)}-{r.randint(0, 999999):06d} total AED {r.randint(100, 999999):,}.00",
    lambda r: f"الاجتماع يوم {r.randint(1, 28)}/{r.randint(1, 12)}/2026 الساعة {r.randint(1, 12)}:30",
    lambda r: f"Location {r.uniform(24, 26):.4f}, {r.uniform(54, 56):.4f}",
    lambda r: f"Bad ID {gen_eid(r, valid=False)} was rejected.",
    lambda r: f"Wrong IBAN {gen_iban(r, valid=False)} bounced.",
    lambda r: f"German IBAN DE{r.randint(10, 99)} {r.randint(1000, 9999)} {r.randint(1000, 9999)} {r.randint(1000, 9999)} {r.randint(1000, 9999)} {r.randint(10, 99)}",
    lambda r: f"الطلب رقم {r.randint(10**6, 10**8)} جاهز للاستلام",
    lambda r: f"Tracking {r.randint(10**11, 10**13)} via Aramex",
    lambda r: f"Flight EK{r.randint(1, 999)} departs at {r.randint(0, 23):02d}:{r.randint(0, 59):02d} from T3",
    lambda r: f"Reading {r.uniform(0, 1):.10f} recorded by sensor {r.randint(1, 500)}",
    lambda r: "شو رايك نروح المول اليوم؟ I'm free after 5",
    lambda r: f"Population grew by {r.randint(1, 9)}.{r.randint(0, 9)}% to {r.randint(9, 11)},{r.randint(100, 999)},{r.randint(100, 999)}",
    lambda r: f"Serial 784{r.randint(10**5, 10**7)} on the device",
    lambda r: f"Passport N{r.randint(10**6, 10**7 - 1)} checked",
]


def build_dataset(seed=2026, per_type=400, negatives=1200, arabic_digit_rate=0.2):
    rng = random.Random(seed)
    rows = []
    for etype, gen in GENERATORS.items():
        for _ in range(per_type):
            value = gen(rng)
            if etype != "UAE_ID_MRZ" and rng.random() < arabic_digit_rate:
                value = value.translate(ARABIC_DIGITS)
            template = rng.choice(TEMPLATES[etype])
            start = template.index("{v}")
            text = template.replace("{v}", value)
            rows.append({"text": text, "gold": [[etype, start, start + len(value)]]})
    for _ in range(negatives):
        rows.append({"text": rng.choice(NEGATIVES)(rng), "gold": []})
    rng.shuffle(rows)
    return rows


# --------------------------------------------------------------- scoring --

def overlap_ratio(gs, ge, ps, pe):
    return max(0, min(ge, pe) - max(gs, ps)) / (ge - gs)


def score(rows, predict, type_map=None):
    """predict(text) -> [(type, start, end)]. Returns per-type counts.

    A gold item is a typed hit when a prediction of the mapped type covers
    at least 90% of it, and a covered hit when a prediction of any type
    does (enough for the value to be removed by redaction).
    """
    stats = defaultdict(lambda: {"gold": 0, "typed": 0, "covered": 0, "false_pos": 0})
    start = time.perf_counter()
    for row in rows:
        preds = predict(row["text"])
        used = set()
        for etype, gs, ge in row["gold"]:
            st = stats[etype]
            st["gold"] += 1
            for i, (pt, ps, pe) in enumerate(preds):
                if overlap_ratio(gs, ge, ps, pe) >= 0.9:
                    mapped = type_map.get(pt, pt) if type_map else pt
                    if mapped == etype and i not in used:
                        used.add(i)
                        st["typed"] += 1
                        break
            if any(overlap_ratio(gs, ge, ps, pe) >= 0.9 for _, ps, pe in preds):
                st["covered"] += 1
        for i, (pt, _ps, _pe) in enumerate(preds):
            mapped = type_map.get(pt) if type_map else pt
            if mapped in ENTITY_TYPES and i not in used:
                stats[mapped]["false_pos"] += 1
    elapsed = time.perf_counter() - start
    return stats, elapsed


def report(name, stats, elapsed, n, precision=True):
    print(f"\n{name}  ({n / elapsed:,.0f} texts/second)")
    head = f"{'entity':<18}{'gold':>6}{'typed recall':>14}{'covered':>10}"
    print(head + (f"{'false pos':>11}{'precision':>11}" if precision else ""))
    for etype in ENTITY_TYPES:
        st = stats[etype]
        g = st["gold"] or 1
        tp, fp = st["typed"], st["false_pos"]
        line = f"{etype:<18}{st['gold']:>6}{tp / g:>14.3f}{st['covered'] / g:>10.3f}"
        if precision:
            line += f"{fp:>11}" + (f"{tp / (tp + fp):>11.3f}" if tp + fp else f"{'n/a':>11}")
        print(line)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--presidio", action="store_true", help="also run stock Presidio")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--dump", help="write the dataset as JSON Lines and exit")
    args = ap.parse_args()

    rows = build_dataset(seed=args.seed)
    if args.dump:
        with open(args.dump, "w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"wrote {len(rows)} rows to {args.dump}")
        return

    positives = sum(1 for r in rows if r["gold"])
    print(f"{len(rows)} texts: {positives} with one entity, {len(rows) - positives} hard negatives")

    stats, elapsed = score(rows, lambda t: [(e.type, e.start, e.end) for e in detect(t)])
    report("uaeguard (strict)", stats, elapsed, len(rows))

    if args.presidio:
        from presidio_analyzer import AnalyzerEngine
        from presidio_analyzer.nlp_engine import NlpEngineProvider

        nlp = NlpEngineProvider(
            nlp_configuration={
                "nlp_engine_name": "spacy",
                "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
            }
        ).create_engine()
        analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])
        type_map = {"IBAN_CODE": "UAE_IBAN", "PHONE_NUMBER": "UAE_PHONE"}
        stats, elapsed = score(
            rows,
            lambda t: [(r.entity_type, r.start, r.end) for r in analyzer.analyze(t, language="en")],
            type_map,
        )
        report("Presidio, default recognizers, English pipeline", stats, elapsed, len(rows), precision=False)
        print(
            "\n'typed recall' needs the right label; 'covered' counts a value flagged under"
            "\nany label (for example an Emirates ID tagged as a date), which would still be"
            "\nremoved by blanket redaction. Precision is not shown for Presidio: the negatives"
            "\ninclude foreign phone numbers and IBANs, which it is right to flag."
        )


if __name__ == "__main__":
    main()
