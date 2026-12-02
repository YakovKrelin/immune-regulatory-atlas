from bioos.experimental.bifurcation_pilot import (
    AbsenceStatus,
    ContextField,
    ContextSpec,
    Direction,
    Observation,
)
from bioos.experimental.pilot_context_bridge import (
    build_pilot_limitations_and_context,
    evaluate_pilot_graduated_evaluation,
)
from immune_regulatory_atlas.inference_modes import InferenceMode


def _make_complete_context() -> ContextSpec:
    return ContextSpec(
        species=ContextField.from_value("Homo sapiens"),
        tissue_or_cell=ContextField.from_value("macrophage"),
        condition_or_stimulus=ContextField.from_value("hypoxia"),
        timepoint=ContextField.from_value("6h"),
        measurement_level="rna",
    )


def test_complete_pilot_context_allows_conditional_inference():
    ctx = _make_complete_context()
    obs = [Observation("IL6", Direction.UP), Observation("TNF", Direction.UP, measurement_level="qpcr")]

    atlas_ctx, limitations = build_pilot_limitations_and_context(ctx, obs, missing_items=[])
    evaluation = evaluate_pilot_graduated_evaluation(ctx, obs)

    assert limitations == []
    assert atlas_ctx.timepoint == "6h"
    assert atlas_ctx.oxygen_level == "hypoxia"
    assert atlas_ctx.measurement_levels == {"IL6": "rna", "TNF": "qpcr"}
    assert evaluation.mode == InferenceMode.CONDITIONAL_INFERENCE


def test_missing_time_duration_stimulus_and_measurement_level_create_limitations():
    ctx = ContextSpec(
        species=ContextField.from_value("Homo sapiens"),
        tissue_or_cell=ContextField.from_value("macrophage"),
        condition_or_stimulus=ContextField(None, AbsenceStatus.UNKNOWN),
        timepoint=ContextField(None, AbsenceStatus.MISSING),
        duration=ContextField(None, AbsenceStatus.MISSING),
        measurement_level=None,
    )
    obs = [Observation("IL6", Direction.UP)]

    _, limitations = build_pilot_limitations_and_context(ctx, obs, missing_items=["extra gap"])
    evaluation = evaluate_pilot_graduated_evaluation(ctx, obs, missing_items=["extra gap"])

    ids = [item.limitation_id for item in limitations]
    assert ids == [
        "PILOT_MISSING_TIME_OR_DURATION",
        "PILOT_MISSING_STIMULUS_OR_OXYGEN",
        "PILOT_MISSING_MEASUREMENT_LEVEL",
    ]
    assert evaluation.mode == InferenceMode.WEAK_INFERENCE


def test_missing_items_without_core_field_gaps_adds_context_gaps_limitation():
    ctx = _make_complete_context()
    obs = [Observation("IL6", Direction.UP)]

    _, limitations = build_pilot_limitations_and_context(ctx, obs, missing_items=["batch_info"])
    evaluation = evaluate_pilot_graduated_evaluation(ctx, obs, missing_items=["batch_info"])

    assert [item.limitation_id for item in limitations] == ["PILOT_CONTEXT_GAPS"]
    assert evaluation.mode == InferenceMode.WEAK_INFERENCE


def test_unknown_direction_observation_maps_to_not_measured():
    ctx = _make_complete_context()
    obs = [Observation("IL6", Direction.UP), Observation("HIF1A", Direction.UNKNOWN)]

    evaluation = evaluate_pilot_graduated_evaluation(ctx, obs)

    assert evaluation.context.measurement_levels["HIF1A"] == "NOT_MEASURED"
    assert evaluation.mode == InferenceMode.PARTIAL_CONDITIONAL_INFERENCE


def test_active_conflict_forces_hard_abstention():
    ctx = _make_complete_context()
    obs = [Observation("IL6", Direction.UP)]

    evaluation = evaluate_pilot_graduated_evaluation(ctx, obs, active_conflicts=["C001"])

    assert evaluation.mode == InferenceMode.HARD_ABSTENTION
    assert evaluation.active_conflicts == ["C001"]
