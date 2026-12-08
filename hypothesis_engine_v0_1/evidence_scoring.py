from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math


class EvidenceTier(str, Enum):
    """Confidence tier derived from a normalized evidence score."""

    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"


DEFAULT_MODERATE_THRESHOLD = 0.45
DEFAULT_HIGH_THRESHOLD = 0.75
_WEIGHT_TOLERANCE = 1e-6


def _validate_unit_interval(name: str, value: float) -> None:
    if not math.isfinite(value) or value < 0.0 or value > 1.0:
        raise ValueError(f"{name} must be finite and within [0.0, 1.0], got {value}")


@dataclass(frozen=True)
class EvidenceFactors:
    """Four normalized evidence quality dimensions in [0.0, 1.0]."""

    evidence_type_score: float
    context_match_score: float
    measurement_fidelity_score: float
    replication_consistency_score: float

    def __post_init__(self) -> None:
        _validate_unit_interval("evidence_type_score", self.evidence_type_score)
        _validate_unit_interval("context_match_score", self.context_match_score)
        _validate_unit_interval(
            "measurement_fidelity_score", self.measurement_fidelity_score
        )
        _validate_unit_interval(
            "replication_consistency_score", self.replication_consistency_score
        )


@dataclass(frozen=True)
class EvidenceWeights:
    """Normalized factor weights summing to 1.0."""

    evidence_type: float = 0.35
    context_match: float = 0.25
    measurement_fidelity: float = 0.20
    replication_consistency: float = 0.20

    def __post_init__(self) -> None:
        _validate_unit_interval("evidence_type", self.evidence_type)
        _validate_unit_interval("context_match", self.context_match)
        _validate_unit_interval("measurement_fidelity", self.measurement_fidelity)
        _validate_unit_interval(
            "replication_consistency", self.replication_consistency
        )
        total = (
            self.evidence_type
            + self.context_match
            + self.measurement_fidelity
            + self.replication_consistency
        )
        if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=_WEIGHT_TOLERANCE):
            raise ValueError(f"weights must sum to 1.0, got {total}")


def score_evidence(
    factors: EvidenceFactors,
    weights: EvidenceWeights | None = None,
) -> float:
    """Compute weighted evidence score clamped to [0.0, 1.0]."""
    active_weights = EvidenceWeights() if weights is None else weights
    raw_score = (
        factors.evidence_type_score * active_weights.evidence_type
        + factors.context_match_score * active_weights.context_match
        + factors.measurement_fidelity_score * active_weights.measurement_fidelity
        + factors.replication_consistency_score
        * active_weights.replication_consistency
    )
    return min(1.0, max(0.0, raw_score))


def classify_tier(
    score: float,
    moderate_threshold: float = DEFAULT_MODERATE_THRESHOLD,
    high_threshold: float = DEFAULT_HIGH_THRESHOLD,
) -> EvidenceTier:
    """Map a normalized score in [0.0, 1.0] to LOW, MODERATE, or HIGH."""
    _validate_unit_interval("score", score)
    _validate_unit_interval("moderate_threshold", moderate_threshold)
    _validate_unit_interval("high_threshold", high_threshold)
    if moderate_threshold >= high_threshold:
        raise ValueError(
            "moderate_threshold must be strictly less than high_threshold"
        )
    if score >= high_threshold:
        return EvidenceTier.HIGH
    if score >= moderate_threshold:
        return EvidenceTier.MODERATE
    return EvidenceTier.LOW