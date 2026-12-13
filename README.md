# uaeguard

[![tests](https://github.com/ttemucin/uaeguard/actions/workflows/tests.yml/badge.svg)](https://github.com/ttemucin/uaeguard/actions/workflows/tests.yml)

Detect and redact UAE personal data in Arabic, English and mixed text,
before it reaches a language model, a log file or another country.

- Pure Python, no dependencies, Python 3.10+
- Checksum-validated: Emirates ID (Luhn), IBAN (mod-97), ID card
  machine-readable zone (ICAO 9303)
- Understands Arabic-Indic digits (٠-٩), typographic dashes and
  right-to-left marks; offsets always refer to your original text
- Works alone, from the command line, or as a Microsoft Presidio recognizer

> **Status: alpha.** Rule-based detectors for a fixed list of identifiers.
> It is a building block, not a compliance product. Read "Limits" first.

## Install

Not on PyPI yet. Install from GitHub:

```bash
pip install git+https://github.com/ttemucin/uaeguard
```

Or work on it locally:

```bash
git clone https://github.com/ttemucin/uaeguard
cd uaeguard
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python examples/quickstart.py
```

## Quick start

```python
from uaeguard import detect, redact

text = "my ID is 784-1990-1234567-6 و رقمي ٠٥٠ ١٢٣ ٤٥٦٧"

for e in detect(text):
    print(e.type, e.score, e.text)
# UAE_EMIRATES_ID 0.95 784-1990-1234567-6
# UAE_PHONE 0.9 ٠٥٠ ١٢٣ ٤٥٦٧

redact(text).text
# 'my ID is <UAE_EMIRATES_ID> و رقمي <UAE_PHONE>'

redact(text, mode="mask").text
# 'my ID is ***-****-****567-6 و رقمي *** *** ٤٥٦٧'

redact(text, mode="hash", salt=SECRET).text
# 'my ID is <UAE_EMIRATES_ID:9777444fbe88039c> و رقمي <UAE_PHONE:...>'
```

(The ID above is synthetic: it only satisfies the check-digit rule.)

## What it finds

| Type | Format | Validation | Score |
|---|---|---|---|
| `UAE_EMIRATES_ID` | `784-YYYY-NNNNNNN-C`, with dashes, spaces, dots, slashes or none | Country code, year, Luhn check digit | 0.95 |
| `UAE_IBAN` | `AE` + 21 digits, grouped or not | ISO 13616 mod-97 | 0.95 |
| `UAE_ID_MRZ` | The `ILARE...` lines on the back of the identity card | ICAO 9303 check digits and the embedded ID's Luhn digit | 0.95 |
| `UAE_PHONE` | `+971`, `00971`, `971` or leading `0`; mobile `5x`, landline `2 3 4 6 7 9` | Pattern | 0.5 to 0.9 |
| `UAE_TRN` | Tax registration number: 15 digits starting `100` | Pattern | 0.55, or 0.8 after a tax keyword |
| `UAE_PO_BOX` | `P.O. Box 123`, `POB 123`, `ص.ب ١٢٣`, `صندوق بريد 123` | Pattern | 0.8 |

Weak matches gain 0.25 when a keyword such as "Tel", "TRN", "هاتف" or
"الرقم الضريبي" appears just before them. Use `min_score` to drop the rest:

```python
detect(text, min_score=0.7)
```

`detect` is strict by default: a value that fails its checksum is dropped.
`redact` is lenient by default: it is still removed, because a missed ID
costs more than a false alarm when text is leaving your system.

## Reading an identity card

```python
from uaeguard import parse_mrz

card = parse_mrz(ocr_text)     # the three lines from the back of the card
card.id_number_formatted       # '784-1990-1234567-6'
card.card_number, card.date_of_birth, card.expiry_date
card.sex, card.nationality, card.surname, card.given_names
card.valid                     # True only if every check digit passes
card.checks                    # which check failed, if any
```

A single misread digit anywhere in the first two lines makes `valid` False,
which is a cheap way to catch OCR errors.

## Audit log and policy

```python
from uaeguard import AuditLog, Policy

log = AuditLog("audit.jsonl")
policy = Policy(allow_redacted_anywhere=False)   # block non-UAE regions

safe = policy.apply(text, destination="my-llm", region="me-central-1", audit=log)
send_to_model(safe.text)

log.verify()   # False if any record was edited, removed or reordered
```

The log stores entity counts, the destination and a hash of the text. It
never stores the text. `Policy` knows the UAE regions of AWS, Azure and
Oracle Cloud.

## Command line

```bash
uaeguard redact notes.txt > notes.redacted.txt
cat chat.log | uaeguard redact --mode mask
uaeguard detect export.csv --json      # exit code 1 if anything was found
```

## Use with Presidio

```bash
pip install "uaeguard[presidio] @ git+https://github.com/ttemucin/uaeguard"
```

```python
from presidio_analyzer import AnalyzerEngine
from uaeguard.guard.presidio import register

analyzer = AnalyzerEngine()
register(analyzer)          # adds UAE recognizers for "en" and "ar"
```

## Text tools

```python
from uaeguard import normalize, script_spans, code_switch_ratio

normalize("مَرْحَبًا يا أحمد هههههههه")       # 'مرحبا يا احمد هه'
[(s.text, s.label) for s in script_spans("يلا 7abibi let's go")]
# [('يلا', 'arabic'), ('7abibi', 'arabizi'), ("let's", 'latin'), ('go', 'latin')]
code_switch_ratio("يلا let's go الحين")   # 0.5
```

## How well does it work?

`python benchmarks/benchmark.py --presidio` builds 3,600 synthetic texts
from a fixed seed (2,400 with one value each, 1,200 hard negatives such as
foreign phone numbers, card numbers and IDs with a wrong check digit).

| Type | uaeguard recall | uaeguard false alarms | Presidio, right label | Presidio, any label |
|---|---|---|---|---|
| Emirates ID | 100% | 0 | 0% | 36% |
| IBAN | 100% | 0 | 81% | 84% |
| Phone | 100% | 0 | 77% | 88% |
| TRN | 100% | 0 | 0% | 50% |
| PO box | 100% | 0 | 0% | 20% |
| ID card MRZ | 100% | 0 | 0% | 0% |

Presidio 2.2 with its default recognizers and the small English model.
"Any label" counts a value flagged as something else, for example an
Emirates ID tagged as a date.

**Read this table sceptically.** The templates were written by the same
people as the detectors, so 100% is an upper bound, not a measurement of
real-world recall. What the table does show is which UAE identifiers a
general-purpose tool does not cover. Presidio is a broader tool and finds
many things this library does not; use them together.

Two checks that do not depend on our own templates:

- **False alarms on unrelated text.** Scanning 272 million characters of
  software documentation, source code and data files in lenient mode gave
  15 matches: 3 real PO boxes and 12 bare numbers that happen to have the
  shape of a UAE phone number or TRN (an ISBN, a DOI, sample numbers).
- **Real cards.** The Emirates ID check digit and all five machine-readable
  zone checks were confirmed on two real cards. That is consistent
  evidence, not proof.

Speed is about 40,000 short texts per second on one core.

## Limits

- **Not found at all:** names, street addresses, passport numbers, dates of
  birth outside the card MRZ, vehicle plates, health or financial details.
  Pair this with a named-entity model or Presidio for those.
- **The Emirates ID check digit rule is community-documented, not published
  by the issuing authority**, and was confirmed on only two cards.
- **A 9 or 10 digit number starting with 0 can look like a UAE phone
  number.** Local numbers without a keyword score 0.5 to 0.75; filter with
  `min_score` if false alarms matter more than misses.
- **TRNs have no public checksum**, so any 15-digit number starting with 100
  in a usual grouping is reported.
- Toll-free and premium numbers (800, 600) are business numbers and are
  not reported.
- Deliberate evasion works: digits spelled as words, or letters inserted
  between digits, are not detected.
- Arabizi without digits ("habibi") cannot be told from English by rules.
- `hash` mode is pseudonymisation. Use a long secret salt and keep it out
  of your code.
- `Policy` has no presets named after laws. Passing these checks does not
  make a system compliant with the UAE PDPL, DIFC or ADGM rules; mapping
  settings to legal obligations needs review by a UAE lawyer.

## Roadmap

1. More rule-based types: passport, trade licence, vehicle plates.
2. Gulf dialect identification and name/address detection in code-switched
   text, as small models downloaded on demand.
3. Integrations for LangChain, LlamaIndex and OpenAI-style clients.
4. Legally reviewed policy presets.

## Related projects

This is not the only library for Gulf identifiers. Before choosing, look at:

- [apii (arabic-pii-py)](https://github.com/Aajil-Labs/arabic-pii-py):
  Arabic and Gulf personal data with reversible tokens, plus name and
  organisation detection through entity models.
- [uae-pii-patterns](https://github.com/mfgrcconsultant/uae-pii-patterns):
  UAE patterns and validators.
- [gulfid](https://github.com/thechamps06-code/gulfid): validation and
  parsing of UAE and Saudi identifiers.
- [Tabayyan](https://github.com/nasser-gh/Tabayyan): Saudi-focused
  detection and redaction.
- [Microsoft Presidio](https://github.com/microsoft/presidio): the general
  framework this library plugs into.

These were found by search and have not been compared feature by feature.
What this library adds, as far as we know: the identity card
machine-readable zone, format-independent pseudonyms, the audit log, a
reproducible benchmark and a large set of format tests.

## Contributing and security

See `CONTRIBUTING.md` and `SECURITY.md`. Never put real personal data in
issues, tests or pull requests.

## Licence

Apache 2.0. See `LICENSE`.
