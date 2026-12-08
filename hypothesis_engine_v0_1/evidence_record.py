from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class EvidenceRecord:
    """Immutable evidence record used across hypothesis evaluation stages."""

    evidence_id: str
    source_id: str
    subject_id: str
    relation: str
    score: float | None = None
    confidence: float = 0.0
    signal_state: str = "MEASURED"

    def __post_init__(self) -> None:
        for field_name, value in (
            ("evidence_id", self.evidence_id),
            ("source_id", self.source_id),
            ("subject_id", self.subject_id),
            ("relation", self.relation),
            ("signal_state", self.signal_state),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")

        if math.isnan(self.confidence) or not (0.0 <= self.confidence <= 1.0):
            raise ValueError(f"confidence must be between 0.0 and 1.0, got {self.confidence}")

        if self.score is not None and not math.isfinite(self.score):
            raise ValueError(f"score must be a finite number when provided, got {self.score}")