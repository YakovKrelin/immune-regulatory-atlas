import math
import pytest

from hypothesis_engine_v0_1.evidence_scoring import (
    DEFAULT_HIGH_THRESHOLD,
    DEFAULT_MODERATE_THRESHOLD,
    EvidenceTier,
    classify_tier,
    map_score_to_tier,
    score_evidence_from_signals,
)
from hypothesis_engine_v0_1.evidence_tier_calibration import (
    REASON_HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE,
    REASON_NO_PERTURBATION_CAP,
    REASON_UNRESOLVED_CONTRADICTION_CAP,
    CalibrationContext,
    calibrate_tier,
)
from hypothesis_engine_v0_1.schemas import DataStatus, EvidenceStatus


@pytest.mark.parametrize(
    ("score", "expected_tier"),
    [
        (0.0, EvidenceTier.LOW),
        (0.25, EvidenceTier.LOW),
        (DEFAULT_MODERATE_THRESHOLD - 1e-6, EvidenceTier.LOW),
        (DEFAULT_MODERATE_THRESHOLD, EvidenceTier.MODERATE),
        (0.60, EvidenceTier.MODERATE),
        (DEFAULT_HIGH_THRESHOLD - 1e-6, EvidenceTier.MODERATE),
        (DEFAULT_HIGH_THRESHOLD, EvidenceTier.HIGH),
        (0.90, EvidenceTier.HIGH),
        (1.0, EvidenceTier.HIGH),
    ],
)
def test_map_score_to_tier_boundaries(score: float, expected_tier: EvidenceTier):
    mapped = map_score_to_tier(score)
    assert mapped == expected_tier
    assert mapped == classify_tier(score)


@pytest.mark.parametrize(
    "invalid_score",
    [-0.01, 1.01, math.nan, math.inf, -math.inf],
)
def test_map_score_to_tier_out_of_range_and_non_finite(invalid_score: float):
    with pytest.raises(ValueError, match="score"):
        map_score_to_tier(invalid_score)


@pytest.mark.parametrize(
    ("mod_thresh", "high_thresh"),
    [
        (-0.1, 0.75),
        (0.45, 1.1),
        (0.75, 0.75),
        (0.80, 0.70),
    ],
)
def test_map_score_to_tier_invalid_thresholds(mod_thresh: float, high_thresh: float):
    with pytest.raises(ValueError):
        map_score_to_tier(0.5, moderate_threshold=mod_thresh, high_threshold=high_thresh)


def test_end_to_end_signal_score_tier_and_calibration():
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
    assert map_score_to_tier(high_score) == EvidenceTier.HIGH

    calibrated = calibrate_tier(
        high_score,
        context=CalibrationContext(
            has_perturbation=False,
            context_matched=True,
            readout_matched=True,
            has_unresolved_contradiction=False,
            high_epistemic_uncertainty=True,
        ),
    )
    assert calibrated.raw_tier == EvidenceTier.HIGH
    assert calibrated.calibrated_tier == EvidenceTier.LOW
    assert calibrated.was_downgraded is True
    assert REASON_NO_PERTURBATION_CAP in calibrated.reasons
    assert REASON_HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE in calibrated.reasons

    contradicted = calibrate_tier(
        high_score,
        context=CalibrationContext(
            has_perturbation=True,
            context_matched=True,
            readout_matched=True,
            has_unresolved_contradiction=True,
            high_epistemic_uncertainty=False,
        ),
    )
    assert contradicted.calibrated_tier == EvidenceTier.LOW
    assert REASON_UNRESOLVED_CONTRADICTION_CAP in contradicted.reasons
