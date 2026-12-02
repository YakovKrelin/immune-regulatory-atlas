from __future__ import annotations

from bioos.experimental.bifurcation_pilot import (
    AbsenceStatus,
    ContextSpec,
    Direction,
    Observation,
)
from immune_regulatory_atlas.inference_modes import (
    InferenceContext,
    InferenceEvaluation,
    InferenceMode,
    Limitation,
    evaluate_graduated_inference,
)


def build_pilot_limitations_and_context(
    context: ContextSpec,
    observations: list[Observation],
    missing_items: list[str],
) -> tuple[InferenceContext, list[Limitation]]:
    limitations: list[Limitation] = []

    if context.timepoint.status != AbsenceStatus.PRESENT and context.duration.status != AbsenceStatus.PRESENT:
        limitations.append(
            Limitation(
                limitation_id="PILOT_MISSING_TIME_OR_DURATION",
                category="missing_context",
                text="Neither context.timepoint nor context.duration is present.",
                severity="moderate",
                affects_mode=True,
                blocks_conditional_inference=True,
                blocked_modes=(InferenceMode.CONDITIONAL_INFERENCE,),
            )
        )

    stimulus_val = context.condition_or_stimulus.value
    if context.condition_or_stimulus.status != AbsenceStatus.PRESENT or not stimulus_val:
        limitations.append(
            Limitation(
                limitation_id="PILOT_MISSING_STIMULUS_OR_OXYGEN",
                category="missing_context",
                text="Condition, stimulus, or oxygen context is missing or not present.",
                severity="moderate",
                affects_mode=True,
                blocks_conditional_inference=True,
                blocked_modes=(InferenceMode.CONDITIONAL_INFERENCE,),
            )
        )

    if context.measurement_level is None:
        limitations.append(
            Limitation(
                limitation_id="PILOT_MISSING_MEASUREMENT_LEVEL",
                category="missing_measurement_level",
                text="Measurement level (RNA, protein, or phenotype) is not specified.",
                severity="moderate",
                affects_mode=True,
                blocks_conditional_inference=True,
                blocked_modes=(InferenceMode.CONDITIONAL_INFERENCE,),
            )
        )

    if missing_items and not limitations:
        limitations.append(
            Limitation(
                limitation_id="PILOT_CONTEXT_GAPS",
                category="missing_context",
                text="; ".join(missing_items),
                severity="moderate",
                affects_mode=True,
                blocks_conditional_inference=True,
                blocked_modes=(InferenceMode.CONDITIONAL_INFERENCE,),
            )
        )

    measurement_levels: dict[str, str] = {}
    for obs in observations:
        key = obs.marker_or_entity.upper()
        if obs.direction == Direction.UNKNOWN:
            measurement_levels[key] = "NOT_MEASURED"
        else:
            measurement_levels[key] = obs.measurement_level or context.measurement_level or "present"

    atlas_ctx = InferenceContext(
        cell_type=context.tissue_or_cell.value,
        timepoint=context.timepoint.value or context.duration.value,
        oxygen_level=stimulus_val,
        measurement_levels=measurement_levels,
    )
    return atlas_ctx, limitations


def evaluate_pilot_graduated_evaluation(
    context: ContextSpec,
    observations: list[Observation],
    missing_items: list[str] | None = None,
    active_conflicts: list[str] | None = None,
    has_supported_signal: bool = True,
) -> InferenceEvaluation:
    atlas_ctx, limitations = build_pilot_limitations_and_context(
        context=context,
        observations=observations,
        missing_items=list(missing_items or []),
    )
    return evaluate_graduated_inference(
        context=atlas_ctx,
        limitations=limitations,
        active_conflicts=list(active_conflicts or []),
        has_supported_signal=has_supported_signal,
    )
