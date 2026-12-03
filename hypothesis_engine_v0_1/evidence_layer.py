from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable, Mapping


class EvidenceType(str, Enum):
    """Supported evidence modalities in the Evidence Layer."""

    TRANSCRIPTOMIC = "transcriptomic"
    PROTEOMIC = "proteomic"
    PERTURBATION = "perturbation"
    CLINICAL_OBSERVATION = "clinical_observation"
    LITERATURE_REPORT = "literature_report"


class EvidenceStrength(str, Enum):
    """Normalized strength tiers for an evidence record."""

    STRONG = "strong"
    MODERATE = "moderate"
    WEAK = "weak"
    CONFLICTING = "conflicting"
    RETRACTED = "retracted"


@dataclass(frozen=True)
class EvidenceRecord:
    """Structured evidence item carrying context, strength, limitations, and provenance."""

    evidence_id: str
    source_type: str
    source_id: str
    context: dict[str, Any] = field(default_factory=dict)
    evidence_type: EvidenceType = EvidenceType.TRANSCRIPTOMIC
    evidence_strength: EvidenceStrength = EvidenceStrength.MODERATE
    limitations: tuple[str, ...] = ()
    provenance: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.evidence_id.strip():
            raise ValueError("evidence_id must be non-empty")
        if not self.source_type.strip():
            raise ValueError("source_type must be non-empty")
        if not self.source_id.strip():
            raise ValueError("source_id must be non-empty")


@dataclass
class EvidenceLayer:
    """Registry and query interface over EvidenceRecord entries."""

    records: list[EvidenceRecord] = field(default_factory=list)

    def add_record(self, record: EvidenceRecord) -> None:
        if any(existing.evidence_id == record.evidence_id for existing in self.records):
            raise ValueError(f"Duplicate evidence_id: {record.evidence_id}")
        self.records.append(record)

    def add_many(self, records: Iterable[EvidenceRecord]) -> None:
        for item in records:
            self.add_record(item)

    def get_by_id(self, evidence_id: str) -> EvidenceRecord | None:
        for item in self.records:
            if item.evidence_id == evidence_id:
                return item
        return None

    def active_records(self, *, include_retracted: bool = False) -> list[EvidenceRecord]:
        if include_retracted:
            return list(self.records)
        return [
            item
            for item in self.records
            if item.evidence_strength != EvidenceStrength.RETRACTED
        ]

    def filter_by_context(
        self,
        required_context: Mapping[str, Any],
        *,
        include_retracted: bool = False,
    ) -> list[EvidenceRecord]:
        pool = self.active_records(include_retracted=include_retracted)
        matched: list[EvidenceRecord] = []
        for item in pool:
            if all(item.context.get(k) == v for k, v in required_context.items()):
                matched.append(item)
        return matched

    def summarize_strength(self) -> dict[str, int]:
        counts: dict[str, int] = {strength.value: 0 for strength in EvidenceStrength}
        for item in self.records:
            counts[item.evidence_strength.value] += 1
        return counts
