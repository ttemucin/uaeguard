# Changelog

## 0.1.0 (2026-12-14)

First public version.

- Detection of Emirates ID numbers (Luhn-checked), UAE IBANs (mod-97
  checked), UAE phone numbers, tax registration numbers, PO boxes and the
  machine-readable zone of the identity card (ICAO check digits).
- `parse_mrz` reads card number, ID number, dates, sex, nationality and
  names from the identity card's machine-readable zone.
- Redaction in three modes: tag, mask and salted hash.
- Hash-chained audit log that never stores the text itself.
- `Policy` for redact-check-log in one call, with a list of UAE cloud regions.
- Arabic normalisation and Arabic / English / Arabizi token tagging.
- Optional Microsoft Presidio recognizer.
- Command-line tool: `uaeguard detect` and `uaeguard redact`.
