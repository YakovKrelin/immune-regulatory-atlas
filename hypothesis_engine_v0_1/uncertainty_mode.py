from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any

from hypothesis_engine_v0_1.uncertainty_schema import (
    UncertaintyProfile,
    validate_uncertainty_profile,
)

DEFAULT_LOW_MAX = 0.35
DEFAULT_MEDIUM_MAX = 0.70
DEFAULT_ALEATORIC_WEIGHT = 0.35
DEFAULT_EPISTEMIC_WEIGHT = 0.65
DEFAULT_MAX_EPISTEMIC_FOR_CONDITIONAL = 0.45
DEFAULT_MAX_EPISTEMIC_FOR_PARTIAL = 0.75


class InferenceUncertaintyMode(str, Enum):
    """Inference mode selected from validated uncertainty levels."""

    CONDITIONAL = "conditional"
    PARTIAL_CONDITIONAL = "partial_conditional"
    ABSTENTION = "abstention"


@dataclass(frozen=True)
class UncertaintyModePolicy:
    """Thresholds and weights governing uncertainty-to-mode mapping."""

    low_max: float = DEFAULT_LOW_MAX
    medium_max: float = DEFAULT_MEDIUM_MAX
    aleatoric_weight: float = DEFAULT_ALEATORIC_WEIGHT
    epistemic_weight: float = DEFAULT_EPISTEMIC_WEIGHT
    max_epistemic_for_conditional: float = DEFAULT_MAX_EPISTEMIC_FOR_CONDITIONAL
    max_epistemic_for_partial: float = DEFAULT_MAX_EPISTEMIC_FOR_PARTIAL


@dataclass(frozen=True)
class UncertaintyModeDecision:
    """Result of mapping an UncertaintyProfile to an inference mode."""

    is_valid: bool
    mode: InferenceUncertaintyMode | None
    effective_uncertainty: float | None
    aleatoric_score: float | None
    epistemic_score: float | None
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _validate_unit_param(value: Any, name: str, errors: list[str]) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"{name} must be numeric, got {type(value).__name__}")
        return None
    num = float(value)
    if not math.isfinite(num) or num < 0.0 or num > 1.0:
        errors.append(f"{name} must be finite and in [0.0, 1.0], got {value!r}")
        return None
    return num


def _validate_policy(policy: Any, errors: list[str]) -> UncertaintyModePolicy | None:
    if not isinstance(policy, UncertaintyModePolicy):
        errors.append(
            f"policy must be an UncertaintyModePolicy instance, got {type(policy).__name__}"
        )
        return None

    low_max = _validate_unit_param(policy.low_max, "policy.low_max", errors)
    medium_max = _validate_unit_param(policy.medium_max, "policy.medium_max", errors)
    alea_w = _validate_unit_param(policy.aleatoric_weight, "policy.aleatoric_weight", errors)
    epis_w = _validate_unit_param(policy.epistemic_weight, "policy.epistemic_weight", errors)
    max_epis_cond = _validate_unit_param(
        policy.max_epistemic_for_conditional,
        "policy.max_epistemic_for_conditional",
        errors,
    )
    max_epis_part = _validate_unit_param(
        policy.max_epistemic_for_partial,
        "policy.max_epistemic_for_partial",
        errors,
    )

    order_valid = True
    if low_max is not None and medium_max is not None and low_max > medium_max:
        errors.append("policy.low_max must not exceed policy.medium_max")
        order_valid = False

    if (
        max_epis_cond is not None
        and max_epis_part is not None
        and max_epis_cond > max_epis_part
    ):
        errors.append(
            "policy.max_epistemic_for_conditional must not exceed policy.max_epistemic_for_partial"
        )
        order_valid = False

    weight_valid = True
    if alea_w is not None and epis_w is not None and (alea_w + epis_w) <= 0.0:
        errors.append("Sum of aleatoric_weight and epistemic_weight must be positive")
        weight_valid = False

    if (
        low_max is None
        or medium_max is None
        or alea_w is None
        or epis_w is None
        or max_epis_cond is None
        or max_epis_part is None
        or not order_valid
        or not weight_valid
    ):
        return None

    return UncertaintyModePolicy(
        low_max=low_max,
        medium_max=medium_max,
        aleatoric_weight=alea_w,
        epistemic_weight=epis_w,
        max_epistemic_for_conditional=max_epis_cond,
        max_epistemic_for_partial=max_epis_part,
    )


def map_uncertainty_to_mode(
    uncertainty_profile: Any,
    policy: Any = None,
) -> UncertaintyModeDecision:
    """Map a validated UncertaintyProfile into conditional, partial_conditional, or abstention."""
    effective_policy = UncertaintyModePolicy() if policy is None else policy
    errors: list[str] = []
    warnings: list[str] = []

    pol = _validate_policy(effective_policy, errors)
    prof_res = validate_uncertainty_profile(uncertainty_profile)

    if not prof_res.is_valid or prof_res.profile is None:
        errors.extend(prof_res.errors)
    warnings.extend(prof_res.warnings)

    if errors or pol is None or prof_res.profile is None:
        return UncertaintyModeDecision(
            is_valid=False,
            mode=None,
            effective_uncertainty=None,
            aleatoric_score=None,
            epistemic_score=None,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )

    alea = prof_res.profile.aleatoric.score
    epis = prof_res.profile.epistemic.score
    total_w = pol.aleatoric_weight + pol.epistemic_weight
    effective_u = ((pol.aleatoric_weight * alea) + (pol.epistemic_weight * epis)) / total_w
    effective_u = min(1.0, max(0.0, effective_u))

    if effective_u > pol.medium_max or epis > pol.max_epistemic_for_partial:
        warnings.append(
            f"High uncertainty (effective={effective_u:.2f}, epistemic={epis:.2f}) -> abstention"
        )
        return UncertaintyModeDecision(
            is_valid=True,
            mode=InferenceUncertaintyMode.ABSTENTION,
            effective_uncertainty=effective_u,
            aleatoric_score=alea,
            epistemic_score=epis,
            errors=(),
            warnings=tuple(warnings),
        )

    if effective_u > pol.low_max or epis > pol.max_epistemic_for_conditional:
        warnings.append(
            f"Moderate uncertainty (effective={effective_u:.2f}, epistemic={epis:.2f}) -> partial_conditional"
        )
        return UncertaintyModeDecision(
            is_valid=True,
            mode=InferenceUncertaintyMode.PARTIAL_CONDITIONAL,
            effective_uncertainty=effective_u,
            aleatoric_score=alea,
            epistemic_score=epis,
            errors=(),
            warnings=tuple(warnings),
        )

    return UncertaintyModeDecision(
        is_valid=True,
        mode=InferenceUncertaintyMode.CONDITIONAL,
        effective_uncertainty=effective_u,
        aleatoric_score=alea,
        epistemic_score=epis,
        errors=(),
        warnings=tuple(warnings),
    )