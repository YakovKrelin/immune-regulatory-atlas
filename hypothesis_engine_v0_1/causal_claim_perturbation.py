from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from hypothesis_engine_v0_1.perturbation_schema import (
    PerturbationType,
    validate_perturbation,
)


class CausalClaimStatus(str, Enum):
    """Causal claim eligibility status derived from perturbation evidence."""

    CAUSAL_CLAIM = "causal_claim"
    CANDIDATE_MECHANISM = "candidate_mechanism"
    NO_CAUSAL_CLAIM = "no_causal_claim"


@dataclass(frozen=True)
class CausalClaimAssessment:
    """Result of gating a causal claim against perturbation validation."""

    allows_causal_claim: bool
    status: CausalClaimStatus
    perturbation_type: PerturbationType | None
    target: str | None
    is_time_course: bool
    biological_replicates: int
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def evaluate_causal_claim_eligibility(perturbation: Any) -> CausalClaimAssessment:
    """Evaluate whether a perturbation supports a causal claim or candidate mechanism.

    Rules:
    - No valid perturbation (or invalid perturbation spec) -> NO_CAUSAL_CLAIM.
    - Observation only (has_perturbation is False and valid) -> CANDIDATE_MECHANISM.
    - Valid perturbation (has_perturbation is True and valid) -> CAUSAL_CLAIM.
    """
    validation = validate_perturbation(perturbation)

    if not validation.is_valid or validation.spec is None:
        return CausalClaimAssessment(
            allows_causal_claim=False,
            status=CausalClaimStatus.NO_CAUSAL_CLAIM,
            perturbation_type=None,
            target=None,
            is_time_course=False,
            biological_replicates=0,
            errors=validation.errors if validation.errors else ("Invalid perturbation specification",),
            warnings=validation.warnings,
        )

    spec = validation.spec
    is_tc = spec.time_course.is_time_course
    bio_reps = spec.replication.biological_replicates

    if not spec.has_perturbation:
        obs_warnings = list(validation.warnings)
        obs_warnings.append(
            "Observation only (no perturbation): restricted to candidate_mechanism"
        )
        return CausalClaimAssessment(
            allows_causal_claim=False,
            status=CausalClaimStatus.CANDIDATE_MECHANISM,
            perturbation_type=None,
            target=None,
            is_time_course=is_tc,
            biological_replicates=bio_reps,
            errors=(),
            warnings=tuple(obs_warnings),
        )

    return CausalClaimAssessment(
        allows_causal_claim=True,
        status=CausalClaimStatus.CAUSAL_CLAIM,
        perturbation_type=spec.perturbation_type,
        target=spec.target,
        is_time_course=is_tc,
        biological_replicates=bio_reps,
        errors=(),
        warnings=validation.warnings,
    )