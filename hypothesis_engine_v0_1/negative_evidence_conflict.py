from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any, Sequence

from hypothesis_engine_v0_1.negative_evidence_schema import (
    NegativeEvidenceSpec,
    NegativeEvidenceType,
    ObservedDirection,
    normalize_observed_direction,
    validate_negative_evidence,
)
from hypothesis_engine_v0_1.uncertainty_mode import InferenceUncertaintyMode

DEFAULT_CRITICAL_CONFLICT_SEVERITY = 0.70
DEFAULT_ABSENCE_CONFLICT_THRESHOLD = 0.60
DEFAULT_IRREPRODUCIBILITY_CONFLICT_THRESHOLD = 0.50
DEFAULT_MAX_CONFLICTS_BEFORE_ABSTENTION = 2

_POLAR_DIRECTIONS: frozenset[ObservedDirection] = frozenset(
    {ObservedDirection.POSITIVE, ObservedDirection.NEGATIVE}
)


@dataclass(frozen=True)
class NegativeEvidenceConflictPolicy:
    """Thresholds governing conflict detection and abstention escalation."""

    critical_conflict_severity: float = DEFAULT_CRITICAL_CONFLICT_SEVERITY
    absence_conflict_threshold: float = DEFAULT_ABSENCE_CONFLICT_THRESHOLD
    irreproducibility_conflict_threshold: float = DEFAULT_IRREPRODUCIBILITY_CONFLICT_THRESHOLD
    max_conflicts_before_abstention: int = DEFAULT_MAX_CONFLICTS_BEFORE_ABSTENTION


@dataclass(frozen=True)
class ConflictDetail:
    """Single detected conflict derived from a validated NegativeEvidenceSpec."""

    target: str
    evidence_type: NegativeEvidenceType
    severity: float
    reason: str


@dataclass(frozen=True)
class NegativeEvidenceConflictResult:
    """Aggregated conflict detection and abstention decision."""

    is_valid: bool
    has_conflict: bool
    should_abstain: bool
    effective_mode: InferenceUncertaintyMode | None
    conflict_count: int
    max_conflict_severity: float
    conflicts: tuple[ConflictDetail, ...] = field(default_factory=tuple)
    errors: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _validate_unit_float(value: Any, name: str, errors: list[str]) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"{name} must be numeric, got {type(value).__name__}")
        return None
    num = float(value)
    if not math.isfinite(num) or num < 0.0 or num > 1.0:
        errors.append(f"{name} must be finite and in [0.0, 1.0], got {value!r}")
        return None
    return num


def _validate_policy(policy: Any, errors: list[str]) -> NegativeEvidenceConflictPolicy | None:
    if not isinstance(policy, NegativeEvidenceConflictPolicy):
        errors.append(
            f"policy must be a NegativeEvidenceConflictPolicy instance, got {type(policy).__name__}"
        )
        return None

    crit = _validate_unit_float(
        policy.critical_conflict_severity, "policy.critical_conflict_severity", errors
    )
    abs_thr = _validate_unit_float(
        policy.absence_conflict_threshold, "policy.absence_conflict_threshold", errors
    )
    irr_thr = _validate_unit_float(
        policy.irreproducibility_conflict_threshold,
        "policy.irreproducibility_conflict_threshold",
        errors,
    )

    max_conf: int | None = None
    if (
        isinstance(policy.max_conflicts_before_abstention, bool)
        or not isinstance(policy.max_conflicts_before_abstention, int)
        or policy.max_conflicts_before_abstention < 1
    ):
        errors.append(
            "policy.max_conflicts_before_abstention must be a positive integer (>= 1)"
        )
    else:
        max_conf = policy.max_conflicts_before_abstention

    if crit is None or abs_thr is None or irr_thr is None or max_conf is None:
        return None

    return NegativeEvidenceConflictPolicy(
        critical_conflict_severity=crit,
        absence_conflict_threshold=abs_thr,
        irreproducibility_conflict_threshold=irr_thr,
        max_conflicts_before_abstention=max_conf,
    )


def evaluate_negative_evidence_conflicts(
    negative_evidence: Any,
    *,
    expected_claim_direction: Any = None,
    base_mode: Any = InferenceUncertaintyMode.CONDITIONAL,
    policy: Any = None,
) -> NegativeEvidenceConflictResult:
    """Detect conflicts from negative evidence and determine abstention / mode escalation."""
    effective_policy = NegativeEvidenceConflictPolicy() if policy is None else policy
    errors: list[str] = []
    warnings: list[str] = []

    pol = _validate_policy(effective_policy, errors)

    if not isinstance(base_mode, InferenceUncertaintyMode):
        errors.append(
            f"base_mode must be an InferenceUncertaintyMode, got {type(base_mode).__name__}"
        )

    claim_dir: ObservedDirection | None = None
    if expected_claim_direction is not None:
        claim_dir = normalize_observed_direction(expected_claim_direction)
        if claim_dir is None:
            errors.append(
                f"Unsupported expected_claim_direction: {expected_claim_direction!r}"
            )

    validated_items: list[NegativeEvidenceSpec] = []
    if not isinstance(negative_evidence, Sequence) or isinstance(
        negative_evidence, (str, bytes)
    ):
        errors.append("negative_evidence must be a sequence of NegativeEvidenceSpec")
    else:
        for idx, raw_item in enumerate(negative_evidence):
            res = validate_negative_evidence(raw_item)
            if not res.is_valid or res.spec is None:
                for err in res.errors:
                    errors.append(f"negative_evidence[{idx}]: {err}")
            else:
                validated_items.append(res.spec)
            warnings.extend(res.warnings)

    if errors or pol is None or not isinstance(base_mode, InferenceUncertaintyMode):
        return NegativeEvidenceConflictResult(
            is_valid=False,
            has_conflict=False,
            should_abstain=False,
            effective_mode=None,
            conflict_count=0,
            max_conflict_severity=0.0,
            conflicts=(),
            errors=tuple(errors),
            warnings=tuple(warnings),
        )

    conflicts: list[ConflictDetail] = []
    critical_directional_conflict = False

    for item in validated_items:
        ev_type = item.evidence_type
        if ev_type is NegativeEvidenceType.OPPOSITE_DIRECTION:
            reason = (
                f"Opposite direction observed ({item.observed_direction.value} vs expected {item.expected_direction.value})"
            )
            conflicts.append(
                ConflictDetail(
                    target=item.target,
                    evidence_type=ev_type,
                    severity=item.severity,
                    reason=reason,
                )
            )
            if item.severity >= pol.critical_conflict_severity:
                critical_directional_conflict = True
        elif ev_type is NegativeEvidenceType.CONTRADICTION:
            reason = f"Direct contradiction recorded for target {item.target}"
            conflicts.append(
                ConflictDetail(
                    target=item.target,
                    evidence_type=ev_type,
                    severity=item.severity,
                    reason=reason,
                )
            )
            if item.severity >= pol.critical_conflict_severity:
                critical_directional_conflict = True
        elif ev_type is NegativeEvidenceType.IRREPRODUCIBILITY:
            if (
                item.severity >= pol.irreproducibility_conflict_threshold
                or item.observed_direction is ObservedDirection.MIXED
            ):
                conflicts.append(
                    ConflictDetail(
                        target=item.target,
                        evidence_type=ev_type,
                        severity=item.severity,
                        reason=f"Irreproducible finding for target {item.target}",
                    )
                )
            else:
                warnings.append(
                    f"Low-severity irreproducibility noted for {item.target} (severity={item.severity:.2f})"
                )
        else:
            if (
                claim_dir in _POLAR_DIRECTIONS
                and item.severity >= pol.absence_conflict_threshold
            ):
                conflicts.append(
                    ConflictDetail(
                        target=item.target,
                        evidence_type=ev_type,
                        severity=item.severity,
                        reason=(
                            f"Expected {claim_dir.value} effect absent for target {item.target}"
                        ),
                    )
                )
            else:
                warnings.append(
                    f"Absence evidence noted for {item.target} without crossing conflict threshold"
                )

    conflict_count = len(conflicts)
    has_conflict = conflict_count > 0
    max_sev = max((c.severity for c in conflicts), default=0.0)

    should_abstain = (
        base_mode is InferenceUncertaintyMode.ABSTENTION
        or critical_directional_conflict
        or conflict_count >= pol.max_conflicts_before_abstention
    )

    if should_abstain:
        effective_mode = InferenceUncertaintyMode.ABSTENTION
        if base_mode is not InferenceUncertaintyMode.ABSTENTION:
            warnings.append(
                f"Negative evidence conflict escalated mode from {base_mode.value} to abstention"
            )
    elif has_conflict and base_mode is InferenceUncertaintyMode.CONDITIONAL:
        effective_mode = InferenceUncertaintyMode.PARTIAL_CONDITIONAL
        warnings.append(
            "Moderate negative evidence conflict downgraded mode from conditional to partial_conditional"
        )
    else:
        effective_mode = base_mode

    return NegativeEvidenceConflictResult(
        is_valid=True,
        has_conflict=has_conflict,
        should_abstain=should_abstain,
        effective_mode=effective_mode,
        conflict_count=conflict_count,
        max_conflict_severity=max_sev,
        conflicts=tuple(conflicts),
        errors=(),
        warnings=tuple(warnings),
    )