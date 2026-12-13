"""A small, explicit policy object: what to redact and where text may go.

No presets named after laws ship yet. Mapping a policy to PDPL, DIFC or
ADGM requirements needs legal review; until that is done, write the
policy your own compliance team has approved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Tuple

from .audit import AuditLog
from .detectors import DETECTORS
from .redact import RedactionResult, redact

# Cloud regions physically located in the UAE.
UAE_REGIONS = (
    "me-central-1",   # AWS, UAE
    "uaenorth",       # Azure, Dubai
    "uaecentral",     # Azure, Abu Dhabi
    "me-dubai-1",     # Oracle, Dubai
    "me-abudhabi-1",  # Oracle, Abu Dhabi
)


class PolicyViolation(Exception):
    """Raised when text would be sent somewhere the policy does not allow."""


@dataclass
class Policy:
    entities: Tuple[str, ...] = field(default_factory=lambda: tuple(DETECTORS))
    mode: str = "tag"
    salt: str = ""
    # None means any region is allowed.
    allowed_regions: Optional[Tuple[str, ...]] = UAE_REGIONS
    # If True, text with no personal data left after redaction may go anywhere.
    allow_redacted_anywhere: bool = True

    def apply(
        self,
        text: str,
        *,
        destination: str,
        region: Optional[str] = None,
        audit: Optional[AuditLog] = None,
    ) -> RedactionResult:
        """Redact ``text`` for sending to ``destination`` and log the event.

        Raises PolicyViolation when the region is not allowed and the
        policy does not permit redacted text to leave.
        """
        result = redact(text, self.entities, mode=self.mode, salt=self.salt)
        in_region = self.allowed_regions is None or region in self.allowed_regions
        allowed = in_region or self.allow_redacted_anywhere
        if audit is not None:
            audit.record(
                "send" if allowed else "blocked",
                text=text,
                entities=result.entities,
                destination=destination,
                region=region,
            )
        if not allowed:
            raise PolicyViolation(
                f"Region {region!r} is not allowed for destination {destination!r}"
            )
        return result
