"""Command line:

    uaeguard detect  [FILE] [--json] [--lenient]
    uaeguard redact  [FILE] [--mode tag|mask|hash] [--salt S] [--strict]

FILE defaults to standard input. ``python -m uaeguard`` works the same way.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from typing import List, Optional

from . import ENTITY_TYPES, __version__, detect, redact


def _read(path: Optional[str]) -> str:
    if path in (None, "-"):
        # Read bytes and decode ourselves so the platform locale never matters.
        data = sys.stdin.buffer.read()
        return data.decode("utf-8-sig", errors="replace")
    with io.open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def _write(text: str) -> None:
    sys.stdout.buffer.write(text.encode("utf-8"))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="uaeguard", description="Detect and redact UAE personal data in text."
    )
    parser.add_argument("--version", action="version", version=f"uaeguard {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("file", nargs="?", help="input file (default: standard input)")
    common.add_argument(
        "--entities", nargs="+", choices=ENTITY_TYPES, metavar="TYPE",
        help="limit to these types: " + ", ".join(ENTITY_TYPES),
    )

    p_detect = sub.add_parser("detect", parents=[common], help="list what was found")
    p_detect.add_argument("--json", action="store_true", help="one JSON object per line")
    p_detect.add_argument("--lenient", action="store_true", help="keep failed checksums")

    p_redact = sub.add_parser("redact", parents=[common], help="print redacted text")
    p_redact.add_argument("--mode", choices=("tag", "mask", "hash"), default="tag")
    p_redact.add_argument("--salt", default="", help="secret salt for --mode hash")
    p_redact.add_argument("--strict", action="store_true", help="skip failed checksums")

    args = parser.parse_args(argv)
    try:
        text = _read(args.file)
    except OSError as exc:
        print(f"uaeguard: {exc}", file=sys.stderr)
        return 2

    if args.command == "detect":
        found = detect(text, args.entities, strict=not args.lenient)
        for ent in found:
            if args.json:
                _write(json.dumps(ent.__dict__, ensure_ascii=False) + "\n")
            else:
                _write(f"{ent.type}\t{ent.start}\t{ent.end}\t{ent.score:.2f}\t{ent.text!r}\n")
        # Exit code 1 when personal data was found, so scripts can gate on it.
        return 1 if found else 0

    result = redact(text, args.entities, mode=args.mode, salt=args.salt, strict=args.strict)
    _write(result.text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
