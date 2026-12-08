from dataclasses import FrozenInstanceError
import pytest

from hypothesis_engine_v0_1.evidence_scoring import (
    EvidenceFactors,
    EvidenceTier,
    EvidenceWeights,
    classify_tier,
    score_evidence,
)


def test_evidence_factors_valid_and_frozen() -> None:
    factors = EvidenceFactors(
        evidence_type_score=1.0,
        context_match_score=0.8,
        measurement_fidelity_score=0.6,
        replication_consistency_score=0.9,
    )
    assert factors.evidence_type_score == pytest.approx(1.0)
    with pytest.raises(FrozenInstanceError):
        factors.context_match_score = 0.5  # type: ignore[misc]


@pytest.mark.parametrize(
    "field_name",
    [
        "evidence_type_score",
        "context_match_score",
        "measurement_fidelity_score",
        "replication_consistency_score",
    ],
)
@pytest.mark.parametrize("bad_value", [-0.01, 1.01, float("nan"), float("inf")])
def test_evidence_factors_rejects_out_of_range_values(
    field_name: str, bad_value: float
) -> None:
    kwargs = {
        "evidence_type_score": 0.5,
        "context_match_score": 0.5,
        "measurement_fidelity_score": 0.5,
        "replication_consistency_score": 0.5,
    }
    kwargs[field_name] = bad_value
    with pytest.raises(ValueError, match=field_name):
        EvidenceFactors(**kwargs)


def test_evidence_weights_rejects_invalid_sum() -> None:
    with pytest.raises(ValueError, match="sum to 1.0"):
        EvidenceWeights(
            evidence_type=0.4,
            context_match=0.3,
            measurement_fidelity=0.2,
            replication_consistency=0.2,
        )


@pytest.mark.parametrize("bad_weight", [-0.1, 1.1, float("nan"), float("-inf")])
def test_evidence_weights_rejects_out_of_bounds_component(bad_weight: float) -> None:
    with pytest.raises(ValueError, match="evidence_type"):
        EvidenceWeights(evidence_type=bad_weight)


def test_score_evidence_with_default_and_custom_weights() -> None:
    factors = EvidenceFactors(
        evidence_type_score=1.0,
        context_match_score=0.8,
        measurement_fidelity_score=0.5,
        replication_consistency_score=0.5,
    )
    expected_default = 1.0 * 0.35 + 0.8 * 0.25 + 0.5 * 0.20 + 0.5 * 0.20
    assert score_evidence(factors) == pytest.approx(expected_default)

    custom = EvidenceWeights(
        evidence_type=0.25,
        context_match=0.25,
        measurement_fidelity=0.25,
        replication_consistency=0.25,
    )
    assert score_evidence(factors, weights=custom) == pytest.approx(0.70)


@pytest.mark.parametrize(
    ("score", "expected_tier"),
    [
        (0.0, EvidenceTier.LOW),
        (0.4499, EvidenceTier.LOW),
        (0.45, EvidenceTier.MODERATE),
        (0.7499, EvidenceTier.MODERATE),
        (0.75, EvidenceTier.HIGH),
        (1.0, EvidenceTier.HIGH),
    ],
)
def test_classify_tier_boundaries(
    score: float, expected_tier: EvidenceTier
) -> None:
    assert classify_tier(score) is expected_tier


@pytest.mark.parametrize("bad_score", [-0.1, 1.1, float("nan"), float("inf")])
def test_classify_tier_rejects_invalid_score(bad_score: float) -> None:
    with pytest.raises(ValueError, match="score"):
        classify_tier(bad_score)


def test_classify_tier_rejects_inverted_thresholds() -> None:
    with pytest.raises(ValueError, match="strictly less"):
        classify_tier(0.5, moderate_threshold=0.75, high_threshold=0.75)