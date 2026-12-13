# Security

## Reporting a problem

Please report vulnerabilities privately through GitHub's "Report a
vulnerability" button on the repository's Security tab, not in a public
issue. Do not include real personal data in a report.

A detector that misses a value is a bug, not a vulnerability; open a normal
issue and describe the format without the real value.

## What this library does not protect against

- It finds a fixed list of UAE identifiers. It does not find names,
  addresses, passport numbers, health data or free-text secrets.
- Rule-based detection can be evaded on purpose, for example by spelling
  digits as words or inserting letters between them.
- `mask` mode keeps the last four characters by default.
- `hash` mode is pseudonymisation, not anonymisation. Phone numbers and IDs
  have few possible values; without a long secret salt the hashes can be
  reversed by trying every value.
- The audit log detects edits to existing records. It cannot detect the
  loss of the newest records or of the whole file, so ship it to
  append-only storage if that matters. It assumes one writing process.
- Passing this library's checks does not make a system compliant with the
  UAE PDPL, DIFC or ADGM data protection rules.
