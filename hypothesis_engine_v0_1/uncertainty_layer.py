from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable


class UncertaintyCategory(str, Enum):
    """Primary sources of epistemic or aleatoric uncertainty in biological inference."""

    MISSING_CONTEXT = "missing_context"
    CONFLICTING_EVIDENCE = "conflicting_evidence"
    PARTIAL_COVERAGE = "partial_coverage"
    MODEL_OR_ASSAY_LIMITATION = "model_or_assay_limitation"
    SAMPLE_OR_BATCH_VARIABILITY = "sample_or_batch_variability"


class UncertaintyLevel(str, Enum):
    """Normalized uncertainty severity bands."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True)
class UncertaintyFactor:
    """A single uncertainty contributor attached to a hypothesis or evaluation."""

    factor_id: str
    category: UncertaintyCategory
    level: UncertaintyLevel
    description: str
    blocks_strong_claim: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.factor_id.strip():
            raise ValueError("factor_id must be non-empty")
        if not self.description.strip():
            raise ValueError("description must be non-empty")


@dataclass(frozen=True)
class UncertaintyAssessment:
    """Aggregated uncertainty profile for a target entity or inference run."""

    target_id: str
    overall_level: UncertaintyLevel
    confidence_score: float
    blocks_strong_claim: bool
    factors: tuple[UncertaintyFactor, ...] = ()

    def __post_init__(self) -> None:
        if not self.target_id.strip():
            raise ValueError("target_id must be non-empty")
        if not (0.0 <= self.confidence_score <= 1.0):
            raise ValueError("confidence_score must be between 0.0 and 1.0")


_LEVEL_RANK: dict[UncertaintyLevel, int] = {
    UncertaintyLevel.LOW: 1,
    UncertaintyLevel.MODERATE: 2,
    UncertaintyLevel.HIGH: 3,
    UncertaintyLevel.CRITICAL: 4,
}

_RANK_TO_LEVEL: dict[int, UncertaintyLevel] = {
    rank: level for level, rank in _LEVEL_RANK.items()
}

_LEVEL_PENALTY: dict[UncertaintyLevel, float] = {
    UncertaintyLevel.LOW: 0.08,
    UncertaintyLevel.MODERATE: 0.20,
    UncertaintyLevel.HIGH: 0.35,
    UncertaintyLevel.CRITICAL: 0.55,
}


@dataclass
class UncertaintyLayer:
    """Evaluates and stores uncertainty profiles across hypotheses and runs."""

    assessments: dict[str, UncertaintyAssessment] = field(default_factory=dict)

    def assess_target(
        self,
        target_id: str,
        factors: Iterable[UncertaintyFactor] = (),
        *,
        base_confidence: float = 0.90,
    ) -> UncertaintyAssessment:
        if not target_id.strip():
            raise ValueError("target_id must be non-empty")
        if not (0.0 <= base_confidence <= 1.0):
            raise ValueError("base_confidence must be between 0.0 and 1.0")

        factor_tuple = tuple(factors)
        if not factor_tuple:
            assessment = UncertaintyAssessment(
                target_id=target_id,
                overall_level=UncertaintyLevel.LOW,
                confidence_score=round(base_confidence, 4),
                blocks_strong_claim=False,
                factors=(),
            )
            self.assessments[target_id] = assessment
            return assessment

        max_rank = max(_LEVEL_RANK[item.level] for item in factor_tuple)
        overall_level = _RANK_TO_LEVEL[max_rank]

        total_penalty = sum(_LEVEL_PENALTY[item.level] for item in factor_tuple)
        confidence = max(0.0, min(1.0, base_confidence - total_penalty))

        blocks_claim = any(
            item.blocks_strong_claim
            or item.level in {UncertaintyLevel.HIGH, UncertaintyLevel.CRITICAL}
            for item in factor_tuple
        )

        assessment = UncertaintyAssessment(
            target_id=target_id,
            overall_level=overall_level,
            confidence_score=round(confidence, 4),
            blocks_strong_claim=blocks_claim,
            factors=factor_tuple,
        )
        self.assessments[target_id] = assessment
        return assessment

    def get_assessment(self, target_id: str) -> UncertaintyAssessment | None:
        return self.assessments.get(target_id)
