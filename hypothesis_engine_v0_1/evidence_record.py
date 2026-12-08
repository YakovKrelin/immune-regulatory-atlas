from dataclasses import dataclass, field
import math
from typing import Any, Literal

DirectionType = Literal["positive", "negative", "neutral", "unknown"]
SignalStateType = Literal["MEASURED", "NOT_MEASURED", "CONFLICTING"]

ALLOWED_DIRECTIONS: frozenset[str] = frozenset(
    {"positive", "negative", "neutral", "unknown"}
)
ALLOWED_SIGNAL_STATES: frozenset[str] = frozenset(
    {"MEASURED", "NOT_MEASURED", "CONFLICTING"}
)


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_finite_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a numeric value")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{field_name} must be finite")
    return numeric


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    source_id: str
    subject_id: str
    relation: str
    object_id: str | None = None
    direction: DirectionType = "unknown"
    signal_state: SignalStateType = "MEASURED"
    score: float | None = None
    confidence: float = 1.0
    context_tags: tuple[str, ...] = field(default_factory=tuple)
    provenance: dict[str, str] = field(default_factory=dict)
    notes: str | None = None

    def __post_init__(self) -> None:
        clean_evidence_id = _require_non_empty_str(self.evidence_id, "evidence_id")
        clean_source_id = _require_non_empty_str(self.source_id, "source_id")
        clean_subject_id = _require_non_empty_str(self.subject_id, "subject_id")
        clean_relation = _require_non_empty_str(self.relation, "relation")

        clean_object_id: str | None = None
        if self.object_id is not None:
            clean_object_id = _require_non_empty_str(self.object_id, "object_id")

        if self.direction not in ALLOWED_DIRECTIONS:
            raise ValueError(f"Invalid direction: {self.direction}")

        if self.signal_state not in ALLOWED_SIGNAL_STATES:
            raise ValueError(f"Invalid signal_state: {self.signal_state}")

        clean_confidence = _require_finite_float(self.confidence, "confidence")
        if not (0.0 <= clean_confidence <= 1.0):
            raise ValueError("confidence must be between 0.0 and 1.0")

        clean_score: float | None = None
        if self.score is not None:
            clean_score = _require_finite_float(self.score, "score")

        if self.signal_state == "NOT_MEASURED" and clean_score is not None:
            raise ValueError("score must be None when signal_state is NOT_MEASURED")

        normalized_tags: list[str] = []
        seen_tags: set[str] = set()
        for tag in self.context_tags:
            clean_tag = _require_non_empty_str(tag, "context_tags item")
            if clean_tag not in seen_tags:
                seen_tags.add(clean_tag)
                normalized_tags.append(clean_tag)

        clean_provenance: dict[str, str] = {}
        for k, v in self.provenance.items():
            clean_k = _require_non_empty_str(k, "provenance key")
            clean_v = _require_non_empty_str(v, f"provenance[{clean_k}]")
            clean_provenance[clean_k] = clean_v

        clean_notes: str | None = None
        if self.notes is not None:
            clean_notes = _require_non_empty_str(self.notes, "notes")

        object.__setattr__(self, "evidence_id", clean_evidence_id)
        object.__setattr__(self, "source_id", clean_source_id)
        object.__setattr__(self, "subject_id", clean_subject_id)
        object.__setattr__(self, "relation", clean_relation)
        object.__setattr__(self, "object_id", clean_object_id)
        object.__setattr__(self, "score", clean_score)
        object.__setattr__(self, "confidence", clean_confidence)
        object.__setattr__(self, "context_tags", tuple(normalized_tags))
        object.__setattr__(self, "provenance", clean_provenance)
        object.__setattr__(self, "notes", clean_notes)