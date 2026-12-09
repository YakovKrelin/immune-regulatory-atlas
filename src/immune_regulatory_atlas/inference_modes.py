from __future__ import annotations

from dataclasses import dataclass, field
from immune_regulatory_atlas.axis_completeness import AtlasCompletenessReport, evaluate_axis_completeness

from enum import Enum
from typing import Literal


class InferenceMode(str, Enum):
    CONDITIONAL_INFERENCE = "CONDITIONAL_INFERENCE"
    PARTIAL_CONDITIONAL_INFERENCE = "PARTIAL_CONDITIONAL_INFERENCE"
    WEAK_INFERENCE = "WEAK_INFERENCE"
    HARD_ABSTENTION = "HARD_ABSTENTION"


SeverityLevel = Literal["low", "moderate", "high"]


@dataclass(frozen=True)
class Limitation:
    limitation_id: str
    text: str
    category: str = "general"
    severity: SeverityLevel = "moderate"
    affects_mode: bool = True
    blocks_conditional_inference: bool = False
    blocked_modes: tuple[InferenceMode, ...] = ()
    target_scope: str = "hypothesis_set"


@dataclass(frozen=True)
class InferenceContext:
    cell_type: str | None = None
    timepoint: str | None = None
    oxygen_level: str | None = None
    measurement_levels: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class InferenceEvaluation:
    context: InferenceContext
    mode: InferenceMode
    applied_limitations: list[str]
    active_conflicts: list[str]
    mode_transition_reason: str


def evaluate_graduated_inference(
    context: InferenceContext,
    limitations: list[Limitation],
    active_conflicts: list[str],
    has_supported_signal: bool = True,
) -> InferenceEvaluation:
    applied_ids = [item.limitation_id for item in limitations]

    # 1. Hard conflicts or absence of any supported signal force hard abstention.
    if active_conflicts or not has_supported_signal:
        reason = (
            f"hard abstention due to active conflicts: {', '.join(active_conflicts)}"
            if active_conflicts
            else "hard abstention due to lack of supported signals"
        )
        return InferenceEvaluation(
            context=context,
            mode=InferenceMode.HARD_ABSTENTION,
            applied_limitations=applied_ids,
            active_conflicts=list(active_conflicts),
            mode_transition_reason=reason,
        )

    blocking_limitations = [
        item
        for item in limitations
        if item.blocks_conditional_inference
        or (item.affects_mode and item.severity == "high")
    ]
    missing_core_context = context.timepoint is None or context.oxygen_level is None
    has_unmeasured = any(
        state == "NOT_MEASURED" for state in context.measurement_levels.values()
    )

    # 2. Missing key context (timepoint/oxygen_level) or blocking limitations downgrade to WEAK_INFERENCE.
    if blocking_limitations or missing_core_context:
        reasons: list[str] = []
        if blocking_limitations:
            reasons.append(
                "blocking limitations: "
                + ", ".join(item.limitation_id for item in blocking_limitations)
            )
        if context.timepoint is None:
            reasons.append("missing timepoint")
        if context.oxygen_level is None:
            reasons.append("missing oxygen_level")
        return InferenceEvaluation(
            context=context,
            mode=InferenceMode.WEAK_INFERENCE,
            applied_limitations=applied_ids,
            active_conflicts=[],
            mode_transition_reason="; ".join(reasons),
        )

    # 3. Partial measurements with full core context and no blocking limitations use PARTIAL_CONDITIONAL_INFERENCE.
    if has_unmeasured:
        return InferenceEvaluation(
            context=context,
            mode=InferenceMode.PARTIAL_CONDITIONAL_INFERENCE,
            applied_limitations=applied_ids,
            active_conflicts=[],
            mode_transition_reason="core context complete but one or more markers are NOT_MEASURED",
        )

    # 4. Full core context, measured signals, and no blocking limitations allow CONDITIONAL_INFERENCE.
    return InferenceEvaluation(
        context=context,
        mode=InferenceMode.CONDITIONAL_INFERENCE,
        applied_limitations=applied_ids,
        active_conflicts=[],
        mode_transition_reason="all required context fields present and no blocking limitations or conflicts",
    )

def evaluate_context_completeness(context: InferenceContext) -> AtlasCompletenessReport:
    """Evaluate 8-axis / 96-factor completeness for an InferenceContext."""
    levels = getattr(context, "measurement_levels", None) or {}
    return evaluate_axis_completeness(levels)

