import math
import pytest

from hypothesis_engine_v0_1.evidence_scoring import (
    DEFAULT_HIGH_THRESHOLD,
    DEFAULT_MODERATE_THRESHOLD,
    EvidenceFactors,
    EvidenceTier,
    EvidenceWeights,
    classify_tier,
    score_evidence,
    score_evidence_from_signals,
)
from hypothesis_engine_v0_1.schemas import DataStatus, EvidenceStatus


def test_evidence_factors_and_weights_validation():
    weights = EvidenceWeights()
    assert math.isclose(
        weights.evidence_type
        + weights.context_match
        + weights.measurement_fidelity
        + weights.replication_consistency,
        1.0,
    )

    with pytest.raises(ValueError, match="evidence_type_score"):
        EvidenceFactors(1.2, 0.5, 0.5, 0.5)

    with pytest.raises(ValueError, match="weights must sum to 1.0"):
        EvidenceWeights(
            evidence_type=0.5,
            context_match=0.5,
            measurement_fidelity=0.5,
            replication_consistency=0.0,
        )


def test_score_evidence_weighted_calculation():
    factors = EvidenceFactors(
        evidence_type_score=1.0,
        context_match_score=0.8,
        measurement_fidelity_score=0.5,
        replication_consistency_score=1.0,
    )
    custom_weights = EvidenceWeights(
        evidence_type=0.4,
        context_match=0.2,
        measurement_fidelity=0.2,
        replication_consistency=0.2,
    )
    expected = 1.0 * 0.4 + 0.8 * 0.2 + 0.5 * 0.2 + 1.0 * 0.2
    assert math.isclose(score_evidence(factors, weights=custom_weights), expected)


def test_classify_tier_thresholds_and_errors():
    assert classify_tier(0.0) == EvidenceTier.LOW
    assert classify_tier(DEFAULT_MODERATE_THRESHOLD - 0.01) == EvidenceTier.LOW
    assert classify_tier(DEFAULT_MODERATE_THRESHOLD) == EvidenceTier.MODERATE
    assert classify_tier(DEFAULT_HIGH_THRESHOLD - 0.01) == EvidenceTier.MODERATE
    assert classify_tier(DEFAULT_HIGH_THRESHOLD) == EvidenceTier.HIGH
    assert classify_tier(1.0) == EvidenceTier.HIGH

    with pytest.raises(ValueError, match="moderate_threshold must be strictly less"):
        classify_tier(0.5, moderate_threshold=0.7, high_threshold=0.7)

    with pytest.raises(ValueError, match="score"):
        classify_tier(math.nan)


def test_score_evidence_from_signals_branches():
    high_score = score_evidence_from_signals(
        data_status=DataStatus.COMPATIBLE,
        evidence_status=EvidenceStatus.SUPPORTED,
        has_perturbation=True,
        context_matched=True,
        readout_matched=True,
        curated_records=2,
        has_unresolved_contradiction=False,
        high_epistemic_uncertainty=False,
    )
    assert high_score >= DEFAULT_HIGH_THRESHOLD

    penalized_score = score_evidence_from_signals(
        data_status=DataStatus.COMPATIBLE,
        evidence_status=EvidenceStatus.PLAUSIBLE,
        has_perturbation=False,
        context_matched=False,
        readout_matched=False,
        curated_records=1,
        has_unresolved_contradiction=True,
        high_epistemic_uncertainty=True,
    )
    assert 0.0 <= penalized_score < DEFAULT_MODERATE_THRESHOLD

    context_mismatch_score = score_evidence_from_signals(
        data_status=DataStatus.COMPATIBLE,
        evidence_status=EvidenceStatus.SUPPORTED,
        has_perturbation=True,
        context_matched=False,
        readout_matched=True,
        curated_records=0,
    )
    assert 0.0 <= context_mismatch_score <= 1.0

    unassessed_score = score_evidence_from_signals(
        data_status=DataStatus.NOT_ASSESSED,
        evidence_status=EvidenceStatus.NOT_ASSESSED,
        curated_records=3,
    )
    assert math.isclose(unassessed_score, 0.33)

    with pytest.raises(ValueError, match="curated_records must be non-negative"):
        score_evidence_from_signals(
            data_status=DataStatus.NOT_ASSESSED,
            evidence_status=EvidenceStatus.NOT_ASSESSED,
            curated_records=-1,
        )
