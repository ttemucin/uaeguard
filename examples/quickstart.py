"""Run from the project root:  python examples/quickstart.py

All values below are synthetic. The Emirates ID is made up and merely
passes the check-digit rule; the IBAN is the public registry example.
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from uaeguard import AuditLog, Policy, code_switch_ratio, detect, normalize, parse_mrz, redact

message = (
    "هلا والله، my Emirates ID is 784-1990-1234567-6 "
    "و رقمي ٠٥٠ ١٢٣ ٤٥٦٧, IBAN AE07 0331 2345 6789 0123 456, "
    "TRN 100123456700003, P.O. Box 12345 pleeeease"
)

print("Normalised :", normalize(message))
print("Mixing     :", round(code_switch_ratio(message), 2))
print()
for ent in detect(message):
    print(f"  {ent.type:<16} {ent.score:.2f}  {ent.text}")
print()
print("Tagged :", redact(message).text)
print("Masked :", redact(message, mode="mask").text)
print("Hashed :", redact(message, mode="hash", salt="use-a-long-secret").text)

# The machine-readable lines on the back of an identity card.
card_back = (
    "ILARE1234567897784199012345676\n"
    "9001158F3001145IND<<<<<<<<<<<6\n"
    "EXAMPLE<<TEST<PERSON<<<<<<<<<<"
)
card = parse_mrz(card_back)
print()
print("Card ID    :", card.id_number_formatted, "| checks passed:", card.valid)
print("Born       :", card.date_of_birth, "| expires:", card.expiry_date)
print("Redacted   :", redact("scan: " + card_back).text)

with tempfile.TemporaryDirectory() as tmp:
    log = AuditLog(Path(tmp) / "audit.jsonl")
    safe = Policy().apply(message, destination="my-llm", region="me-central-1", audit=log)
    print()
    print("Sent to model :", safe.text)
    print("Audit intact  :", log.verify())
