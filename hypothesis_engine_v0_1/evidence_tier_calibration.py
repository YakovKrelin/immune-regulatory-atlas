from __future__ import annotations

from dataclasses import dataclass

from hypothesis_engine_v0_1.evidence_scoring import (
    DEFAULT_HIGH_THRESHOLD,
    DEFAULT_MODERATE_THRESHOLD,
    EvidenceTier,
    classify_tier,
)

REASON_NO_PERTURBATION_CAP = "NO_PERTURBATION_CAP"
REASON_CONTEXT_MISMATCH_CAP = "CONTEXT_MISMATCH_CAP"
REASON_READOUT_MISMATCH_CAP = "READOUT_MISMATCH_CAP"
REASON_UNRESOLVED_CONTRADICTION_CAP = "UNRESOLVED_CONTRADICTION_CAP"
REASON_HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE = "HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE"

_TIER_ORDER: tuple[EvidenceTier, ...] = (
    EvidenceTier.LOW,
    EvidenceTier.MODERATE,
    EvidenceTier.HIGH,
)


def _step_down_tier(tier: EvidenceTier) -> EvidenceTier:
    idx = _TIER_ORDER.index(tier)
    if idx == 0:
        return EvidenceTier.LOW
    return _TIER_ORDER[idx - 1]


def _cap_tier(tier: EvidenceTier, max_tier: EvidenceTier) -> EvidenceTier:
    if _TIER_ORDER.index(tier) > _TIER_ORDER.index(max_tier):
        return max_tier
    return tier


@dataclass(frozen=True)
class CalibrationContext:
    """Epistemic flags governing tier calibration."""

    has_perturbation: bool = False
    context_matched: bool = True
    readout_matched: bool = True
    has_unresolved_contradiction: bool = False
    high_epistemic_uncertainty: bool = False


@dataclass(frozen=True)
class CalibratedTierResult:
    """Result of calibrating a raw score into an epistemic evidence tier."""

    score: float
    raw_tier: EvidenceTier
    calibrated_tier: EvidenceTier
    was_downgraded: bool
    reasons: tuple[str, ...]


def calibrate_tier(
    score: float,
    context: CalibrationContext | None = None,
    moderate_threshold: float = DEFAULT_MODERATE_THRESHOLD,
    high_threshold: float = DEFAULT_HIGH_THRESHOLD,
) -> CalibratedTierResult:
    """Calibrate a normalized score in [0.0, 1.0] using epistemic guardrails."""
    raw_tier = classify_tier(
        score,
        moderate_threshold=moderate_threshold,
        high_threshold=high_threshold,
    )
    ctx = CalibrationContext() if context is None else context

    tier = raw_tier
    reasons: list[str] = []

    if not ctx.has_perturbation:
        capped = _cap_tier(tier, EvidenceTier.MODERATE)
        if capped is not tier:
            tier = capped
            reasons.append(REASON_NO_PERTURBATION_CAP)

    if not ctx.context_matched:
        capped = _cap_tier(tier, EvidenceTier.MODERATE)
        if capped is not tier:
            tier = capped
            reasons.append(REASON_CONTEXT_MISMATCH_CAP)

    if not ctx.readout_matched:
        capped = _cap_tier(tier, EvidenceTier.MODERATE)
        if capped is not tier:
            tier = capped
            reasons.append(REASON_READOUT_MISMATCH_CAP)

    if ctx.has_unresolved_contradiction:
        capped = _cap_tier(tier, EvidenceTier.LOW)
        if capped is not tier:
            tier = capped
            reasons.append(REASON_UNRESOLVED_CONTRADICTION_CAP)

    if ctx.high_epistemic_uncertainty:
        stepped = _step_down_tier(tier)
        if stepped is not tier:
            tier = stepped
            reasons.append(REASON_HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE)

    reason_tuple = tuple(reasons)
    return CalibratedTierResult(
        score=score,
        raw_tier=raw_tier,
        calibrated_tier=tier,
        was_downgraded=len(reason_tuple) > 0,
        reasons=reason_tuple,
    )