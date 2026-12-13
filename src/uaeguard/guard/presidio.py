"""Optional adapter: use uaeguard detectors inside Microsoft Presidio.

    pip install "uaeguard[presidio]"

    from presidio_analyzer import AnalyzerEngine
    from uaeguard.guard.presidio import register

    analyzer = AnalyzerEngine()
    register(analyzer)
    analyzer.analyze("ID 784-1990-1234567-6", language="en")
"""

from __future__ import annotations

from typing import List, Sequence

try:
    from presidio_analyzer import EntityRecognizer, RecognizerResult
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        'Presidio is not installed. Run: pip install "uaeguard[presidio]"'
    ) from exc

from .detectors import DETECTORS, detect


class UAERecognizer(EntityRecognizer):
    """One Presidio recognizer covering every uaeguard entity type."""

    def __init__(self, supported_language: str = "en", strict: bool = True):
        self.strict = strict
        super().__init__(
            supported_entities=list(DETECTORS),
            supported_language=supported_language,
            name=f"UAERecognizer_{supported_language}",
        )

    def load(self) -> None:  # nothing to load; rules only
        pass

    def analyze(self, text: str, entities: Sequence[str], nlp_artifacts=None) -> List[RecognizerResult]:
        wanted = [e for e in (entities or DETECTORS) if e in DETECTORS]
        if not wanted:
            return []
        return [
            RecognizerResult(entity_type=e.type, start=e.start, end=e.end, score=e.score)
            for e in detect(text, wanted, strict=self.strict)
        ]


def register(analyzer, languages: Sequence[str] = ("en", "ar"), strict: bool = True) -> None:
    """Add UAE recognizers to an existing Presidio AnalyzerEngine."""
    for lang in languages:
        analyzer.registry.add_recognizer(UAERecognizer(supported_language=lang, strict=strict))
