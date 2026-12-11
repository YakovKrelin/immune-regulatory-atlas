from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Sequence

from hypothesis_engine_v0_1.perturbation_schema import (
    PerturbationSpec,
    validate_perturbation,
)


class NegativeEvidenceType(str, Enum):
    """Canonical negative-evidence categories for hypothesis evaluation."""

    ABSENCE = "absence"
    OPPOSITE_DIRECTION = "opposite_direction"
    CONTRADICTION = "contradiction"
    IRREPRODUCIBILITY = "irreproducibility"


class ObservedDirection(str, Enum):
    """Observed or expected directional polarity for a signal or effect."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    NONE = "none"
    MIXED = "mixed"


_NEGATIVE_EVIDENCE_ALIASES: dict[str, NegativeEvidenceType] = {
    "absence": NegativeEvidenceType.ABSENCE,
    "no_effect": NegativeEvidenceType.ABSENCE,
    "null_effect": NegativeEvidenceType.ABSENCE,
    "no_response": NegativeEvidenceType.ABSENCE,
    "opposite_direction": NegativeEvidenceType.OPPOSITE_DIRECTION,
    "opposite": NegativeEvidenceType.OPPOSITE_DIRECTION,
    "reverse_direction": NegativeEvidenceType.OPPOSITE_DIRECTION,
    "inverse_direction": NegativeEvidenceType.OPPOSITE_DIRECTION,
    "contradiction": NegativeEvidenceType.CONTRADICTION,
    "contradictory": NegativeEvidenceType.CONTRADICTION,
    "conflict": NegativeEvidenceType.CONTRADICTION,
    "conflicting": NegativeEvidenceType.CONTRADICTION,
    "irreproducibility": NegativeEvidenceType.IRREPRODUCIBILITY,
    "non_reproducible": NegativeEvidenceType.IRREPRODUCIBILITY,
    "unreproducible": NegativeEvidenceType.IRREPRODUCIBILITY,
    "failure_to_replicate": NegativeEvidenceType.IRREPRODUCIBILITY,
}

_DIRECTION_ALIASES: dict[str, ObservedDirection] = {
    "positive": ObservedDirection.POSITIVE,
    "pos": ObservedDirection.POSITIVE,
    "up": ObservedDirection.POSITIVE,
    "negative": ObservedDirection.NEGATIVE,
    "neg": ObservedDirection.NEGATIVE,
    "down": ObservedDirection.NEGATIVE,
    "none": ObservedDirection.NONE,
    "null": ObservedDirection.NONE,
    "no_change": ObservedDirection.NONE,
    "mixed": ObservedDirection.MIXED,
    "discordant": ObservedDirection.MIXED,
}

_POLAR_DIRECTIONS: frozenset[ObservedDirection] = frozenset(
    {ObservedDirection.POSITIVE, ObservedDirection.NEGATIVE}
)


@dataclass(frozen=True)
class NegativeEvidenceSpec:
    """Structured representation of negative or non-confirming evidence."""

    evidence_type: Any
    target: str
    expected_direction: Any = None
    observed_direction: Any = None
    severity: float = 0.5
    perturbation: PerturbationSpec | None = None
    replicate_agreement: float | None = None
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class NegativeEvidenceValidationResult:
    """Outcome of validating a NegativeEvidenceSpec."""

    is_valid: bool
    spec: NegativeEvidenceSpec | None
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _normalize_token(raw_val: Any) -> str | None:
    if isinstance(raw_val, bool) or not isinstance(raw_val, str):
        return None
    cleaned = " ".join(raw_val.strip().lower().replace("-", "_").split()).replace(" ", "_")
    return cleaned if cleaned else None


def normalize_negative_evidence_type(raw_type: Any) -> NegativeEvidenceType | None:
    """Normalize a NegativeEvidenceType enum or alias string."""
    if isinstance(raw_type, NegativeEvidenceType):
        return raw_type
    token = _normalize_token(raw_type)
    if token is None:
        return None
    return _NEGATIVE_EVIDENCE_ALIASES.get(token)


def normalize_observed_direction(raw_dir: Any) -> ObservedDirection | None:
    """Normalize an ObservedDirection enum or alias string."""
    if isinstance(raw_dir, ObservedDirection):
        return raw_dir
    token = _normalize_token(raw_dir)
    if token is None:
        return None
    return _DIRECTION_ALIASES.get(token)


def _validate_unit_float(value: Any, name: str, errors: list[str]) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"{name} must be numeric, got {type(value).__name__}")
        return None
    num = float(value)
    if not math.isfinite(num) or num < 0.0 or num > 1.0:
        errors.append(f"{name} must be finite and in [0.0, 1.0], got {value!r}")
        return None
    return num


def _validate_notes(raw_notes: Any, errors: list[str]) -> tuple[str, ...] | None:
    if not isinstance(raw_notes, Sequence) or isinstance(raw_notes, (str, bytes)):
        errors.append("notes must be a sequence of strings")
        return None
    cleaned: list[str] = []
    valid = True
    for item in raw_notes:
        if not isinstance(item, str) or not item.strip():
            errors.append(f"Each note must be a non-empty string, got {item!r}")
            valid = False
            continue
        cleaned.append(item.strip())
    return tuple(cleaned) if valid else None


def _validate_optional_direction(
    raw_dir: Any,
    field_name: str,
    errors: list[str],
) -> tuple[ObservedDirection | None, bool]:
    if raw_dir is None:
        return None, True
    norm = normalize_observed_direction(raw_dir)
    if norm is None:
        errors.append(f"Unsupported {field_name}: {raw_dir!r}")
        return None, False
    return norm, True


def validate_negative_evidence(spec: Any) -> NegativeEvidenceValidationResult:
    """Validate a NegativeEvidenceSpec and enforce category-specific consistency."""
    if not isinstance(spec, NegativeEvidenceSpec):
        return NegativeEvidenceValidationResult(
            is_valid=False,
            spec=None,
            errors=(f"Expected NegativeEvidenceSpec, got {type(spec).__name__}",),
            warnings=(),
        )

    errors: list[str] = []
    warnings: list[str] = []

    ev_type = normalize_negative_evidence_type(spec.evidence_type)
    if ev_type is None:
        errors.append(f"Unsupported or invalid evidence_type: {spec.evidence_type!r}")

    clean_target: str | None = None
    if not isinstance(spec.target, str) or not spec.target.strip():
        errors.append("target must be a non-empty string")
    else:
        clean_target = spec.target.strip()

    exp_dir, exp_ok = _validate_optional_direction(
        spec.expected_direction, "expected_direction", errors
    )
    obs_dir, obs_ok = _validate_optional_direction(
        spec.observed_direction, "observed_direction", errors
    )

    severity = _validate_unit_float(spec.severity, "severity", errors)

    rep_agreement: float | None = None
    rep_ok = True
    if spec.replicate_agreement is not None:
        parsed_rep = _validate_unit_float(
            spec.replicate_agreement, "replicate_agreement", errors
        )
        if parsed_rep is None:
            rep_ok = False
        else:
            rep_agreement = parsed_rep

    pert_clean: PerturbationSpec | None = None
    pert_ok = True
    if spec.perturbation is not None:
        pert_res = validate_perturbation(spec.perturbation)
        if not pert_res.is_valid or pert_res.spec is None:
            pert_ok = False
            errors.extend(pert_res.errors)
        else:
            pert_clean = pert_res.spec
        warnings.extend(pert_res.warnings)

    notes_clean = _validate_notes(spec.notes, errors)

    if (
        ev_type is None
        or clean_target is None
        or not exp_ok
        or not obs_ok
        or severity is None
        or not rep_ok
        or not pert_ok
        or notes_clean is None
    ):
        return NegativeEvidenceValidationResult(
            is_valid=False,
            spec=None,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )

    if ev_type is NegativeEvidenceType.ABSENCE:
        if obs_dir in _POLAR_DIRECTIONS:
            errors.append(
                f"absence evidence cannot have a polar observed_direction ({obs_dir.value})"
            )
        if obs_dir is None:
            obs_dir = ObservedDirection.NONE
    elif ev_type is NegativeEvidenceType.OPPOSITE_DIRECTION:
        if exp_dir not in _POLAR_DIRECTIONS or obs_dir not in _POLAR_DIRECTIONS:
            errors.append(
                "opposite_direction requires both expected_direction and observed_direction to be positive or negative"
            )
        elif exp_dir is obs_dir:
            errors.append(
                "opposite_direction requires observed_direction to oppose expected_direction"
            )
    elif ev_type is NegativeEvidenceType.CONTRADICTION:
        if obs_dir is None:
            obs_dir = ObservedDirection.MIXED
        if obs_dir is ObservedDirection.NONE and not notes_clean:
            errors.append(
                "contradiction with observed_direction=none requires explanatory notes"
            )
    else:
        if obs_dir is None:
            obs_dir = ObservedDirection.MIXED
        if rep_agreement is not None and rep_agreement >= 0.8:
            warnings.append(
                f"High replicate_agreement ({rep_agreement:.2f}) recorded alongside irreproducibility"
            )

    if errors:
        return NegativeEvidenceValidationResult(
            is_valid=False,
            spec=None,
            errors=tuple(errors),
            warnings=tuple(warnings),
        )

    normalized_spec = NegativeEvidenceSpec(
        evidence_type=ev_type,
        target=clean_target,
        expected_direction=exp_dir,
        observed_direction=obs_dir,
        severity=severity,
        perturbation=pert_clean,
        replicate_agreement=rep_agreement,
        notes=notes_clean,
    )
    return NegativeEvidenceValidationResult(
        is_valid=True,
        spec=normalized_spec,
        errors=(),
        warnings=tuple(warnings),
    )