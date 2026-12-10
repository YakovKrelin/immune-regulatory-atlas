from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from hypothesis_engine_v0_1.context_schema import BiologicalContext

MatchStatus = Literal["match", "partial", "mismatch"]
FieldMatchState = Literal["exact", "partial", "mismatch", "unspecified"]

_TIME_TO_HOURS: dict[str, float] = {
    "s": 1.0 / 3600.0,
    "min": 1.0 / 60.0,
    "h": 1.0,
    "d": 24.0,
}

# Canonical base units: molar/concentration in base scale and MOI as unitless ratio.
_DOSE_TO_BASE: dict[str, tuple[str, float]] = {
    "ng/ml": ("mass_conc", 1.0),
    "ug/ml": ("mass_conc", 1000.0),
    "nm": ("molar_conc", 1.0),
    "um": ("molar_conc", 1000.0),
    "mm": ("molar_conc", 1_000_000.0),
    "moi": ("moi", 1.0),
}


@dataclass(frozen=True)
class ContextMatchPolicy:
    """Thresholds and comparison rules for matching an observed context against a target."""

    timepoint_partial_rel_tol: float = 0.25
    timepoint_partial_abs_hours: float = 2.0
    dose_partial_rel_tol: float = 0.25
    strict_missing_optional: bool = False


@dataclass(frozen=True)
class ContextMatchResult:
    """Structured outcome of comparing an observed BiologicalContext to a target."""

    status: MatchStatus
    field_states: dict[str, FieldMatchState]
    reasons: list[str]
    score: float


def _compare_str_field(
    name: str,
    target_val: str | None,
    observed_val: str | None,
    *,
    hard_mismatch: bool,
    strict_missing: bool,
) -> tuple[FieldMatchState, str | None]:
    if target_val is None or observed_val is None:
        if strict_missing and target_val != observed_val:
            return ("mismatch", f"{name}: missing value in strict mode")
        return ("unspecified", None)
    if target_val == observed_val:
        return ("exact", None)
    if hard_mismatch:
        return ("mismatch", f"{name}: '{observed_val}' != '{target_val}'")
    return ("partial", f"{name}: '{observed_val}' differs from '{target_val}'")


def _compare_timepoint(
    target: BiologicalContext,
    observed: BiologicalContext,
    policy: ContextMatchPolicy,
) -> tuple[FieldMatchState, str | None]:
    if (
        target.timepoint is None
        or target.timepoint_unit is None
        or observed.timepoint is None
        or observed.timepoint_unit is None
    ):
        return ("unspecified", None)

    t_hours = target.timepoint * _TIME_TO_HOURS[target.timepoint_unit]
    o_hours = observed.timepoint * _TIME_TO_HOURS[observed.timepoint_unit]
    delta = abs(o_hours - t_hours)

    if delta == 0.0:
        return ("exact", None)

    allowed_delta = max(policy.timepoint_partial_abs_hours, t_hours * policy.timepoint_partial_rel_tol)
    if delta <= allowed_delta:
        return ("partial", f"timepoint delta {delta:.3g}h within tolerance {allowed_delta:.3g}h")

    return ("mismatch", f"timepoint delta {delta:.3g}h exceeds tolerance {allowed_delta:.3g}h")


def _compare_dose(
    target: BiologicalContext,
    observed: BiologicalContext,
    policy: ContextMatchPolicy,
) -> tuple[FieldMatchState, str | None]:
    if (
        target.dose is None
        or target.dose_unit is None
        or observed.dose is None
        or observed.dose_unit is None
    ):
        return ("unspecified", None)

    t_group, t_scale = _DOSE_TO_BASE[target.dose_unit]
    o_group, o_scale = _DOSE_TO_BASE[observed.dose_unit]
    if t_group != o_group:
        return (
            "mismatch",
            f"dose unit family '{o_group}' incompatible with '{t_group}'",
        )

    t_val = target.dose * t_scale
    o_val = observed.dose * o_scale
    if o_val == t_val:
        return ("exact", None)

    if t_val == 0.0:
        return ("mismatch", "dose changed from 0 to non-zero")

    rel_diff = abs(o_val - t_val) / t_val
    if rel_diff <= policy.dose_partial_rel_tol:
        return ("partial", f"dose relative delta {rel_diff:.2%} within {policy.dose_partial_rel_tol:.0%}")

    return ("mismatch", f"dose relative delta {rel_diff:.2%} exceeds {policy.dose_partial_rel_tol:.0%}")


def match_context(
    target: BiologicalContext,
    observed: BiologicalContext,
    policy: ContextMatchPolicy | None = None,
) -> ContextMatchResult:
    """Compare an observed BiologicalContext against a target BiologicalContext."""
    active_policy = policy if policy is not None else ContextMatchPolicy()
    field_states: dict[str, FieldMatchState] = {}
    reasons: list[str] = []

    hard_str_specs: list[tuple[str, str | None, str | None]] = [
        ("organism", target.organism, observed.organism),
        ("stimulus", target.stimulus, observed.stimulus),
        ("measurement_level", target.measurement_level, observed.measurement_level),
        ("control", target.control, observed.control),
    ]
    soft_str_specs: list[tuple[str, str | None, str | None]] = [
        ("cell_type", target.cell_type, observed.cell_type),
        ("cell_state", target.cell_state, observed.cell_state),
        ("tissue", target.tissue, observed.tissue),
    ]

    for name, t_val, o_val in hard_str_specs:
        state, reason = _compare_str_field(
            name,
            t_val,
            o_val,
            hard_mismatch=True,
            strict_missing=active_policy.strict_missing_optional,
        )
        field_states[name] = state
        if reason is not None:
            reasons.append(reason)

    for name, t_val, o_val in soft_str_specs:
        state, reason = _compare_str_field(
            name,
            t_val,
            o_val,
            hard_mismatch=False,
            strict_missing=active_policy.strict_missing_optional,
        )
        field_states[name] = state
        if reason is not None:
            reasons.append(reason)

    tp_state, tp_reason = _compare_timepoint(target, observed, active_policy)
    field_states["timepoint"] = tp_state
    if tp_reason is not None:
        reasons.append(tp_reason)

    dose_state, dose_reason = _compare_dose(target, observed, active_policy)
    field_states["dose"] = dose_state
    if dose_reason is not None:
        reasons.append(dose_reason)

    states = list(field_states.values())
    has_mismatch = any(s == "mismatch" for s in states)
    has_partial = any(s == "partial" for s in states)

    if has_mismatch:
        status: MatchStatus = "mismatch"
    elif has_partial:
        status = "partial"
    else:
        status = "match"

    comparable = [s for s in states if s != "unspecified"]
    points = sum(
        1.0 if s == "exact" else (0.5 if s == "partial" else 0.0)
        for s in comparable
    )
    score = round(points / len(comparable), 4)

    return ContextMatchResult(
        status=status,
        field_states=field_states,
        reasons=reasons,
        score=score,
    )
