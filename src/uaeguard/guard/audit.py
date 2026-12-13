"""Tamper-evident audit log for AI data flows.

Each record stores what was detected and where the text was sent, never
the text itself. Records are hash-chained: every entry includes the hash
of the previous one, so editing or deleting a line breaks verification.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, Optional

from .detectors import Entity

_GENESIS = "0" * 64


def _hash_record(record: Dict[str, Any]) -> str:
    payload = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class AuditLog:
    """Append-only JSON Lines log with a SHA-256 hash chain.

    Safe to share between threads. Use one writing process per file: two
    processes appending to the same file would fork the chain.
    """

    def __init__(self, path: str):
        self.path = os.fspath(path)
        self._lock = threading.Lock()
        self._last = self._read_last_hash()

    def _read_last_hash(self) -> str:
        if not os.path.exists(self.path):
            return _GENESIS
        last = _GENESIS
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    last = json.loads(line)["hash"]
        return last

    def record(
        self,
        action: str,
        *,
        text: Optional[str] = None,
        entities: Iterable[Entity] = (),
        destination: Optional[str] = None,
        region: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Append one event. ``text`` is only hashed, never stored."""
        counts: Dict[str, int] = {}
        for ent in entities:
            counts[ent.type] = counts.get(ent.type, 0) + 1
        with self._lock:
            record: Dict[str, Any] = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "action": action,
                "text_sha256": (
                    hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()
                    if text is not None
                    else None
                ),
                "entity_counts": counts,
                "destination": destination,
                "region": region,
                "meta": meta or {},
                "prev": self._last,
            }
            record["hash"] = _hash_record(record)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            self._last = record["hash"]
        return record

    def verify(self) -> bool:
        """Return True if no record has been altered, removed or reordered."""
        if not os.path.exists(self.path):
            return True
        prev = _GENESIS
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                    claimed = record.pop("hash")
                except (ValueError, KeyError):
                    return False
                if record.get("prev") != prev or _hash_record(record) != claimed:
                    return False
                prev = claimed
        return True
