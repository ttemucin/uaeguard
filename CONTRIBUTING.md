# Contributing

Thanks for helping. The most useful contributions are small and concrete:

1. **A missed value or a false alarm.** Add one line to `FOUND` or
   `IGNORED` in `tests/test_formats.py`, then fix the pattern.
2. **A new entity type.** Add a finder and, where one exists, a checksum
   validator in `src/uaeguard/guard/detectors.py`; add tests and a row in
   the README table. Cite a public source for the format.
3. **Gulf dialect resources.** Word lists and normalisation rules, with
   their licence.

## Rules

- **Never commit real personal data.** No real Emirates IDs, phone numbers,
  IBANs, names or card scans, in code, tests, issues or pull requests. Use
  the generators in `tests/conftest.py`. If you need to report a real value
  that was missed, describe its shape (for example "784, slash, four
  digits, ...") without the value.
- No runtime dependencies in the core package.
- Offsets returned by `detect` must always refer to the original text.
- Run `pytest` and `python benchmarks/benchmark.py` before opening a pull
  request.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```
