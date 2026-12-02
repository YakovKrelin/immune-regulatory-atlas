from immune_regulatory_atlas.inference_modes import (
    InferenceContext,
    InferenceMode,
    Limitation,
    evaluate_graduated_inference,
)


def test_missing_timepoint_blocks_conditional_inference():
    ctx = InferenceContext(
        cell_type="macrophage",
        timepoint=None,
        oxygen_level="hypoxia",
        measurement_levels={"IL6": "mRNA"},
    )
    lim = Limitation(
        limitation_id="L001",
        category="missing_context",
        text="Unknown timepoint.",
        severity="moderate",
        affects_mode=True,
        blocks_conditional_inference=True,
        blocked_modes=(InferenceMode.CONDITIONAL_INFERENCE,),
    )

    result = evaluate_graduated_inference(ctx, [lim], active_conflicts=[])

    assert result.mode == InferenceMode.WEAK_INFERENCE
    assert result.mode != InferenceMode.CONDITIONAL_INFERENCE
    assert result.applied_limitations == ["L001"]
    assert "L001" in result.mode_transition_reason


def test_partial_not_measured_yields_partial_conditional_inference():
    ctx = InferenceContext(
        cell_type="macrophage",
        timepoint="6h",
        oxygen_level="1% O2",
        measurement_levels={"IL6": "mRNA", "HIF1A": "NOT_MEASURED"},
    )

    result = evaluate_graduated_inference(ctx, limitations=[], active_conflicts=[])

    assert result.mode == InferenceMode.PARTIAL_CONDITIONAL_INFERENCE
    assert result.active_conflicts == []


def test_direct_conflict_forces_hard_abstention():
    ctx = InferenceContext(
        cell_type="macrophage",
        timepoint="6h",
        oxygen_level="21% O2",
        measurement_levels={"IL6": "mRNA"},
    )

    result = evaluate_graduated_inference(ctx, limitations=[], active_conflicts=["C001"])

    assert result.mode == InferenceMode.HARD_ABSTENTION
    assert result.active_conflicts == ["C001"]


def test_no_supported_signal_forces_hard_abstention():
    ctx = InferenceContext(
        cell_type="macrophage",
        timepoint="6h",
        oxygen_level="1% O2",
        measurement_levels={"IL6": "mRNA"},
    )

    result = evaluate_graduated_inference(
        ctx, limitations=[], active_conflicts=[], has_supported_signal=False
    )

    assert result.mode == InferenceMode.HARD_ABSTENTION
    assert "lack of supported signals" in result.mode_transition_reason


def test_blocking_limitation_with_full_context_and_missing_oxygen_downgrades():
    ctx_blocked = InferenceContext(
        cell_type="macrophage",
        timepoint="6h",
        oxygen_level="1% O2",
        measurement_levels={"IL6": "mRNA"},
    )
    lim = Limitation(
        limitation_id="L002",
        text="High-severity protocol limitation.",
        severity="high",
        affects_mode=True,
        blocks_conditional_inference=False,
    )

    blocked_res = evaluate_graduated_inference(ctx_blocked, [lim], active_conflicts=[])
    assert blocked_res.mode == InferenceMode.WEAK_INFERENCE
    assert "L002" in blocked_res.mode_transition_reason

    ctx_no_o2 = InferenceContext(
        cell_type="macrophage",
        timepoint="6h",
        oxygen_level=None,
        measurement_levels={"IL6": "mRNA"},
    )
    o2_res = evaluate_graduated_inference(ctx_no_o2, limitations=[], active_conflicts=[])
    assert o2_res.mode == InferenceMode.WEAK_INFERENCE
    assert "missing oxygen_level" in o2_res.mode_transition_reason


def test_complete_context_and_measurements_allows_conditional_inference():
    ctx = InferenceContext(
        cell_type="macrophage",
        timepoint="6h",
        oxygen_level="1% O2",
        measurement_levels={"IL6": "mRNA", "HIF1A": "mRNA"},
    )

    result = evaluate_graduated_inference(ctx, limitations=[], active_conflicts=[])

    assert result.mode == InferenceMode.CONDITIONAL_INFERENCE
