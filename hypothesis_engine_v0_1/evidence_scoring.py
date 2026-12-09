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


_DATA_STATUS_FIDELITY: dict[str, float] = {
    "compatible": 0.90,
    "partially_compatible": 0.65,
    "conflicting": 0.25,
    "not_assessed": 0.0,
}

_EVIDENCE_STATUS_SUPPORT: dict[str, float] = {
    "supported": 0.90,
    "plausible": 0.60,
    "contradicted": 0.20,
    "not_assessed": 0.0,
}


def _status_value(status: object) -> str:
    raw = getattr(status, "value", status)
    return str(raw).strip().lower()


def score_evidence_from_signals(
    *,
    data_status: object,
    evidence_status: object,
    has_perturbation: bool = False,
    context_matched: bool = True,
    readout_matched: bool = True,
    curated_records: int = 0,
    has_unresolved_contradiction: bool = False,
    high_epistemic_uncertainty: bool = False,
    weights: EvidenceWeights | None = None,
) -> float:
    """Build EvidenceFactors from domain signals and compute weighted score in [0.0, 1.0]."""
    if curated_records < 0:
        raise ValueError(f"curated_records must be non-negative, got {curated_records}")

    ev_key = _status_value(evidence_status)
    data_key = _status_value(data_status)

    base_type = _EVIDENCE_STATUS_SUPPORT.get(ev_key, 0.0)
    if curated_records > 0 and ev_key in {"supported", "plausible"}:
        curation_bonus = min(0.10, 0.05 * curated_records)
        evidence_type_score = min(1.0, base_type + curation_bonus)
    else:
        evidence_type_score = base_type

    context_match_score = 1.0 if context_matched else 0.35

    base_fidelity = _DATA_STATUS_FIDELITY.get(data_key, 0.0)
    if not readout_matched:
        base_fidelity *= 0.5
    if has_unresolved_contradiction:
        base_fidelity *= 0.5
    measurement_fidelity_score = min(1.0, max(0.0, base_fidelity))

    replication_score = 0.85 if has_perturbation else 0.40
    if high_epistemic_uncertainty:
        replication_score = max(0.0, replication_score - 0.25)

    factors = EvidenceFactors(
        evidence_type_score=evidence_type_score,
        context_match_score=context_match_score,
        measurement_fidelity_score=measurement_fidelity_score,
        replication_consistency_score=replication_score,
    )
    return score_evidence(factors, weights=weights)


def map_score_to_tier(
    score: float,
    moderate_threshold: float = DEFAULT_MODERATE_THRESHOLD,
    high_threshold: float = DEFAULT_HIGH_THRESHOLD,
) -> EvidenceTier:
    """Validate score in [0.0, 1.0] and map deterministically to EvidenceTier."""
    return classify_tier(
        score,
        moderate_threshold=moderate_threshold,
        high_threshold=high_threshold,
    )
