"""uaeguard: UAE-ready text normalisation and personal-data guardrails."""

from .guard.audit import AuditLog
from .guard.detectors import ENTITY_TYPES, Entity, detect
from .guard.mrz import EmiratesIDMRZ, parse_mrz
from .guard.policy import Policy, PolicyViolation
from .guard.redact import RedactionResult, redact
from .text.normalize import normalize, normalize_digits
from .text.script import code_switch_ratio, script_spans

__version__ = "0.1.0"

__all__ = [
    "ENTITY_TYPES",
    "AuditLog",
    "EmiratesIDMRZ",
    "Entity",
    "Policy",
    "PolicyViolation",
    "RedactionResult",
    "code_switch_ratio",
    "detect",
    "normalize",
    "normalize_digits",
    "parse_mrz",
    "redact",
    "script_spans",
]
