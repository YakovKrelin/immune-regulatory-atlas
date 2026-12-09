import pytest

from hypothesis_engine_v0_1 import engine as engine_mod
from hypothesis_engine_v0_1.evidence_scoring import (
    DEFAULT_HIGH_THRESHOLD,
    DEFAULT_MODERATE_THRESHOLD,
    EvidenceTier,
    map_score_to_tier,
    score_evidence_from_signals,
)
from hypothesis_engine_v0_1.evidence_tier_calibration import CalibrationContext
from hypothesis_engine_v0_1.schemas import DataStatus, DecisionStatus, EvidenceStatus, HypothesisEvaluation


def test_engine_wiring_helpers_and_thresholds():
    assert hasattr(engine_mod, "_compute_signal_calibration_score")
    assert hasattr(engine_mod, "_compute_calibration_score")
    assert hasattr(engine_mod, "_apply_hypothesis_calibration")
    assert DEFAULT_MODERATE_THRESHOLD == 0.45
    assert DEFAULT_HIGH_THRESHOLD == 0.75


def test_apply_hypothesis_calibration_invokes_signal_scoring_and_tier_mapping():
    ev = HypothesisEvaluation(
        hypothesis_id="H1",
        name="Test Hypothesis",
        evidence_status=EvidenceStatus.SUPPORTED,
        evidence_conflict=False,
        supporting_evidence=["ev-1", "ev-2"],
        contradicting_evidence=[],
        data_status=DataStatus.COMPATIBLE,
        decision_status=DecisionStatus.NOT_ASSESSED,
    )
    ctx = CalibrationContext(
        has_perturbation=True,
        context_matched=True,
        readout_matched=True,
        has_unresolved_contradiction=False,
        high_epistemic_uncertainty=False,
    )

    sig_score = engine_mod._compute_signal_calibration_score(ev, ctx, has_conflict=False)
    assert isinstance(sig_score, float)
    assert 0.0 <= sig_score <= 1.0
    assert isinstance(map_score_to_tier(sig_score), EvidenceTier)

    updated = engine_mod._apply_hypothesis_calibration(ev, context=ctx, has_conflict=False)
    assert updated.calibrated_tier in {EvidenceTier.LOW, EvidenceTier.MODERATE, EvidenceTier.HIGH}


@pytest.mark.parametrize(
    ("data_status", "evidence_status", "expected_tier"),
    [
        (DataStatus.NOT_ASSESSED, EvidenceStatus.NOT_ASSESSED, EvidenceTier.LOW),
        (DataStatus.COMPATIBLE, EvidenceStatus.PLAUSIBLE, EvidenceTier.MODERATE),
    ],
)
def test_signal_score_tier_mapping_cases(
    data_status: DataStatus,
    evidence_status: EvidenceStatus,
    expected_tier: EvidenceTier,
):
    score = score_evidence_from_signals(
        data_status=data_status,
        evidence_status=evidence_status,
        has_perturbation=False,
        context_matched=True,
        readout_matched=True,
        curated_records=0,
    )
    assert map_score_to_tier(score) == expected_tier
