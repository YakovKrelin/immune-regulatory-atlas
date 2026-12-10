from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any

from hypothesis_engine_v0_1.causal_claim_perturbation import (
    CausalClaimStatus,
    evaluate_causal_claim_eligibility,
)
from hypothesis_engine_v0_1.perturbation_schema import PerturbationType
from hypothesis_engine_v0_1.uncertainty_schema import (
    UncertaintyProfile,
    validate_uncertainty_profile,
)

DEFAULT_ALEATORIC_PENALTY_WEIGHT = 0.35
DEFAULT_EPISTEMIC_PENALTY_WEIGHT = 0.65
DEFAULT_MAX_TOTAL_PENALTY = 0.90
DEFAULT_MAX_EPISTEMIC_FOR_CAUSAL_CLAIM = 0.75


@dataclass(frozen=True)
class UncertaintyAdjustedScoreResult:
    """Hypothesis or evidence score adjusted by an UncertaintyProfile."""

    is_valid: bool
    base_score: float | None
    adjusted_score: float | None
    aleatoric_score: float | None
    epistemic_score: float | None
    penalty_factor: float | None
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class UncertaintyGatedCausalResult:
    """Causal claim decision combining perturbation eligibility and UncertaintyProfile."""

    is_valid: bool
    allows_causal_claim: bool
    epistemic_gated: bool
    status: CausalClaimStatus
    perturbation_type: PerturbationType | None
    target: str | None
    aleatoric_score: float | None
    epistemic_score: float | None
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _validate_non_bool_unit_float(value: Any, name: str, errors: list[str]) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"{name} must be numeric, got {type(value).__name__}")
        return None
    num = float(value)
    if not math.isfinite(num) or num < 0.0 or num > 1.0:
        errors.append(f"{name} must be finite and in [0.0, 1.0], got {value!r}")
        return None
    return num


def compute_uncertainty_adjusted_score(
    base_score: Any,
    uncertainty_profile: Any,
    *,
    aleatoric_penalty_weight: float = DEFAULT_ALEATORIC_PENALTY_WEIGHT,
    epistemic_penalty_weight: float = DEFAULT_EPISTEMIC_PENALTY_WEIGHT,
    max_total_penalty: float = DEFAULT_MAX_TOTAL_PENALTY,
    allow_negative_score: bool = False,
) -> UncertaintyAdjustedScoreResult:
    """Adjust a numeric base score using validated aleatoric and epistemic uncertainty."""
    errors: list[str] = []
    warnings: list[str] = []

    base_num: float | None = None
    if isinstance(base_score, bool) or not isinstance(base_score, (int, float)):
        errors.append(f"base_score must be numeric, got {type(base_score).__name__}")
    else:
        candidate = float(base_score)
        if not math.isfinite(candidate):
            errors.append("base_score must be finite (not NaN or inf)")
        elif not allow_negative_score and candidate < 0.0:
            errors.append("base_score must be non-negative")
        else:
            base_num = candidate

    alea_w = _validate_non_bool_unit_float(
        aleatoric_penalty_weight, "aleatoric_penalty_weight", errors
    )
    epis_w = _validate_non_bool_unit_float(
        epistemic_penalty_weight, "epistemic_penalty_weight", errors
    )
    max_pen = _validate_non_bool_unit_float(
        max_total_penalty, "max_total_penalty", errors
    )

    profile_res = validate_uncertainty_profile(uncertainty_profile)
    if not profile_res.is_valid or profile_res.profile is None:
        errors.extend(profile_res.errors)
    warnings.extend(profile_res.warnings)

    if (
        errors
        or base_num is None
        or alea_w is None
        or epis_w is None
        or max_pen is None
        or profile_res.profile is None
    ):
        return UncertaintyAdjustedScoreResult(
            is_valid=False,
            base_score=base_num,
            adjusted_score=None,
            aleatoric_score=None,
            epistemic_score=None,
            penalty_factor=None,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )

    alea_score = profile_res.profile.aleatoric.score
    epis_score = profile_res.profile.epistemic.score

    raw_penalty = (alea_w * alea_score) + (epis_w * epis_score)
    penalty = min(max_pen, max(0.0, raw_penalty))
    adjusted = base_num * (1.0 - penalty)

    return UncertaintyAdjustedScoreResult(
        is_valid=True,
        base_score=base_num,
        adjusted_score=adjusted,
        aleatoric_score=alea_score,
        epistemic_score=epis_score,
        penalty_factor=penalty,
        errors=(),
        warnings=tuple(warnings),
    )


def gate_causal_claim_with_uncertainty(
    perturbation: Any,
    uncertainty_profile: Any,
    *,
    max_epistemic_for_causal_claim: float = DEFAULT_MAX_EPISTEMIC_FOR_CAUSAL_CLAIM,
) -> UncertaintyGatedCausalResult:
    """Gate causal claim eligibility using both perturbation rules and epistemic uncertainty."""
    errors: list[str] = []
    warnings: list[str] = []

    max_epis = _validate_non_bool_unit_float(
        max_epistemic_for_causal_claim,
        "max_epistemic_for_causal_claim",
        errors,
    )

    causal_eval = evaluate_causal_claim_eligibility(perturbation)
    errors.extend(causal_eval.errors)
    warnings.extend(causal_eval.warnings)

    profile_res = validate_uncertainty_profile(uncertainty_profile)
    if not profile_res.is_valid or profile_res.profile is None:
        errors.extend(profile_res.errors)
    warnings.extend(profile_res.warnings)

    if errors or max_epis is None or profile_res.profile is None:
        return UncertaintyGatedCausalResult(
            is_valid=False,
            allows_causal_claim=False,
            epistemic_gated=False,
            status=CausalClaimStatus.NO_CAUSAL_CLAIM,
            perturbation_type=None,
            target=None,
            aleatoric_score=None,
            epistemic_score=None,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )

    alea_score = profile_res.profile.aleatoric.score
    epis_score = profile_res.profile.epistemic.score

    if causal_eval.status is CausalClaimStatus.CANDIDATE_MECHANISM:
        return UncertaintyGatedCausalResult(
            is_valid=True,
            allows_causal_claim=False,
            epistemic_gated=False,
            status=CausalClaimStatus.CANDIDATE_MECHANISM,
            perturbation_type=None,
            target=None,
            aleatoric_score=alea_score,
            epistemic_score=epis_score,
            errors=(),
            warnings=tuple(warnings),
        )

    if epis_score > max_epis:
        gated_warnings = list(warnings)
        gated_warnings.append(
            f"Epistemic uncertainty ({epis_score:.2f}) exceeds causal claim threshold ({max_epis:.2f}); downgraded to candidate_mechanism"
        )
        return UncertaintyGatedCausalResult(
            is_valid=True,
            allows_causal_claim=False,
            epistemic_gated=True,
            status=CausalClaimStatus.CANDIDATE_MECHANISM,
            perturbation_type=causal_eval.perturbation_type,
            target=causal_eval.target,
            aleatoric_score=alea_score,
            epistemic_score=epis_score,
            errors=(),
            warnings=tuple(gated_warnings),
        )

    return UncertaintyGatedCausalResult(
        is_valid=True,
        allows_causal_claim=True,
        epistemic_gated=False,
        status=CausalClaimStatus.CAUSAL_CLAIM,
        perturbation_type=causal_eval.perturbation_type,
        target=causal_eval.target,
        aleatoric_score=alea_score,
        epistemic_score=epis_score,
        errors=(),
        warnings=tuple(warnings),
    )