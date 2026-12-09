from dataclasses import FrozenInstanceError
import pytest

from hypothesis_engine_v0_1.evidence_scoring import EvidenceTier
from hypothesis_engine_v0_1.evidence_tier_calibration import (
    REASON_CONTEXT_MISMATCH_CAP,
    REASON_HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE,
    REASON_NO_PERTURBATION_CAP,
    REASON_READOUT_MISMATCH_CAP,
    REASON_UNRESOLVED_CONTRADICTION_CAP,
    CalibratedTierResult,
    CalibrationContext,
    calibrate_tier,
)


def test_calibration_context_defaults_and_immutability() -> None:
    ctx = CalibrationContext()
    assert ctx.has_perturbation is False
    assert ctx.context_matched is True
    assert ctx.readout_matched is True
    assert ctx.has_unresolved_contradiction is False
    assert ctx.high_epistemic_uncertainty is False
    with pytest.raises(FrozenInstanceError):
        ctx.has_perturbation = True  # type: ignore[misc]


def test_calibrate_tier_high_with_full_support_stays_high() -> None:
    ctx = CalibrationContext(
        has_perturbation=True,
        context_matched=True,
        readout_matched=True,
        has_unresolved_contradiction=False,
        high_epistemic_uncertainty=False,
    )
    result = calibrate_tier(0.85, context=ctx)
    assert isinstance(result, CalibratedTierResult)
    assert result.score == pytest.approx(0.85)
    assert result.raw_tier is EvidenceTier.HIGH
    assert result.calibrated_tier is EvidenceTier.HIGH
    assert result.was_downgraded is False
    assert result.reasons == ()


def test_calibrate_tier_default_context_caps_high_for_missing_perturbation() -> None:
    result = calibrate_tier(0.85)
    assert result.raw_tier is EvidenceTier.HIGH
    assert result.calibrated_tier is EvidenceTier.MODERATE
    assert result.was_downgraded is True
    assert result.reasons == (REASON_NO_PERTURBATION_CAP,)

    res_mod = calibrate_tier(0.60)
    assert res_mod.raw_tier is EvidenceTier.MODERATE
    assert res_mod.calibrated_tier is EvidenceTier.MODERATE
    assert res_mod.was_downgraded is False
    assert res_mod.reasons == ()


def test_calibrate_tier_context_and_readout_mismatches_cap_high() -> None:
    ctx_context_mismatch = CalibrationContext(
        has_perturbation=True,
        context_matched=False,
        readout_matched=True,
    )
    res_ctx = calibrate_tier(0.82, context=ctx_context_mismatch)
    assert res_ctx.calibrated_tier is EvidenceTier.MODERATE
    assert res_ctx.reasons == (REASON_CONTEXT_MISMATCH_CAP,)

    res_mod_ctx = calibrate_tier(0.60, context=ctx_context_mismatch)
    assert res_mod_ctx.raw_tier is EvidenceTier.MODERATE
    assert res_mod_ctx.calibrated_tier is EvidenceTier.MODERATE
    assert res_mod_ctx.was_downgraded is False
    assert res_mod_ctx.reasons == ()

    ctx_readout_mismatch = CalibrationContext(
        has_perturbation=True,
        context_matched=True,
        readout_matched=False,
    )
    res_readout = calibrate_tier(0.82, context=ctx_readout_mismatch)
    assert res_readout.calibrated_tier is EvidenceTier.MODERATE
    assert res_readout.reasons == (REASON_READOUT_MISMATCH_CAP,)

    res_mod_readout = calibrate_tier(0.60, context=ctx_readout_mismatch)
    assert res_mod_readout.raw_tier is EvidenceTier.MODERATE
    assert res_mod_readout.calibrated_tier is EvidenceTier.MODERATE
    assert res_mod_readout.was_downgraded is False
    assert res_mod_readout.reasons == ()


def test_calibrate_tier_unresolved_contradiction_caps_at_low() -> None:
    ctx = CalibrationContext(
        has_perturbation=True,
        context_matched=True,
        readout_matched=True,
        has_unresolved_contradiction=True,
    )
    res_high = calibrate_tier(0.90, context=ctx)
    assert res_high.raw_tier is EvidenceTier.HIGH
    assert res_high.calibrated_tier is EvidenceTier.LOW
    assert res_high.was_downgraded is True
    assert res_high.reasons == (REASON_UNRESOLVED_CONTRADICTION_CAP,)

    res_low = calibrate_tier(0.20, context=ctx)
    assert res_low.raw_tier is EvidenceTier.LOW
    assert res_low.calibrated_tier is EvidenceTier.LOW
    assert res_low.was_downgraded is False
    assert res_low.reasons == ()


def test_calibrate_tier_high_epistemic_uncertainty_steps_down_one_tier() -> None:
    ctx = CalibrationContext(
        has_perturbation=True,
        context_matched=True,
        readout_matched=True,
        high_epistemic_uncertainty=True,
    )
    res_high = calibrate_tier(0.80, context=ctx)
    assert res_high.calibrated_tier is EvidenceTier.MODERATE
    assert res_high.reasons == (REASON_HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE,)

    res_mod = calibrate_tier(0.55, context=ctx)
    assert res_mod.calibrated_tier is EvidenceTier.LOW
    assert res_mod.reasons == (REASON_HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE,)

    res_low = calibrate_tier(0.20, context=ctx)
    assert res_low.calibrated_tier is EvidenceTier.LOW
    assert res_low.was_downgraded is False
    assert res_low.reasons == ()


def test_calibrate_tier_combined_caps_and_uncertainty() -> None:
    ctx = CalibrationContext(
        has_perturbation=False,
        context_matched=False,
        readout_matched=False,
        has_unresolved_contradiction=False,
        high_epistemic_uncertainty=True,
    )
    res = calibrate_tier(0.88, context=ctx)
    assert res.raw_tier is EvidenceTier.HIGH
    assert res.calibrated_tier is EvidenceTier.LOW
    assert res.was_downgraded is True
    assert res.reasons == (
        REASON_NO_PERTURBATION_CAP,
        REASON_HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE,
    )


def test_calibrate_tier_propagates_invalid_score() -> None:
    with pytest.raises(ValueError, match="score"):
        calibrate_tier(1.5)