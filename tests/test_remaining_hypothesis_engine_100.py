from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from hypothesis_engine_v0_1.pairwise_relations import (
    _extract_hypothesis_id,
    _extract_program_state,
    evaluate_pairwise_relation,
)
from hypothesis_engine_v0_1.program_aggregation import (
    AggregatedProgramStatus,
    MarkerStatus,
    _normalize_status,
    aggregate_program_markers,
)
from hypothesis_engine_v0_1.stage5_governance_and_pilot import (
    InferenceMode as Stage5InferenceMode,
    Limitation,
    _derive_decision_status,
    build_pilot_analysis_from_sources,
    resolve_inference_mode,
    run_isolated_core_evaluation,
)
from hypothesis_engine_v0_1.schemas import InferenceMode as SchemaInferenceMode


@dataclass
class _ProgramObj:
    direction: Any
    hypotheses: Any


def test_pairwise_extractors_and_object_program_state() -> None:
    with pytest.raises(ValueError, match="Hypothesis identifier must be non-empty"):
        _extract_hypothesis_id("   ")

    assert _extract_hypothesis_id({"name": "H_MAP"}) == "H_MAP"

    with pytest.raises(ValueError, match="Unable to extract hypothesis identifier"):
        _extract_hypothesis_id({"hypothesis_id": "", "id": None, "name": "   "})

    @dataclass
    class _HypObj:
        hypothesis_id: str

    assert _extract_hypothesis_id(_HypObj(hypothesis_id="H_OBJ")) == "H_OBJ"

    with pytest.raises(ValueError, match="Unable to extract hypothesis identifier"):
        _extract_hypothesis_id(12345)

    prog = _ProgramObj(direction="up", hypotheses=["H1", "", "H2"])
    direction, hyps = _extract_program_state(prog)
    assert direction == "UP"
    assert hyps == ("H1", "H2")

    rel = evaluate_pairwise_relation(
        "H1",
        "H2",
        programs={"prog_obj": prog},
    )
    assert rel.relation is not None
    assert "prog_obj" in rel.shared_programs


def test_program_aggregation_normalize_down_and_invalid_combination(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _normalize_status("  down ") == "DOWN"

    res_full_down = aggregate_program_markers([MarkerStatus.DOWN, "down"])
    assert res_full_down.status == AggregatedProgramStatus.DOWN
    assert not res_full_down.is_partial
    assert res_full_down.down_count == 2

    res_partial_down = aggregate_program_markers([MarkerStatus.DOWN, MarkerStatus.NOT_MEASURED])
    assert res_partial_down.status == AggregatedProgramStatus.PARTIAL_DOWN
    assert res_partial_down.is_partial
    assert res_partial_down.not_measured_count == 1

    monkeypatch.setattr(
        "hypothesis_engine_v0_1.program_aggregation._normalize_status",
        lambda _: "CUSTOM_UNSUPPORTED",
    )
    with pytest.raises(ValueError, match="Unsupported marker status combination"):
        aggregate_program_markers(["UP"])


def test_stage5_limitation_modes_decision_statuses_and_pilot_dedup() -> None:
    with pytest.raises(ValueError, match="limitation_id must be non-empty"):
        Limitation(limitation_id="   ", text="Valid limitation text")

    lim_auto_mode = Limitation(
        limitation_id="lim_auto",
        text="Blocks conditional inference without explicit affects_mode",
        affects_mode=False,
        blocks_conditional_inference=True,
    )
    assert lim_auto_mode.affects_mode is True

    mode_weak_blocked = resolve_inference_mode(
        has_direct_conflict=False,
        has_timepoint=True,
        has_oxygen_level=True,
        has_complete_conditions=False,
        limitations=[lim_auto_mode],
    )
    assert mode_weak_blocked.value == "weak_inference"
    assert _derive_decision_status(mode_weak_blocked).value == "provisional"

    lim_non_blocking = Limitation(
        limitation_id="lim_soft",
        text="Non-blocking limitation",
        affects_mode=True,
        blocks_conditional_inference=False,
    )
    mode_partial_cond = resolve_inference_mode(
        has_direct_conflict=False,
        has_timepoint=True,
        has_oxygen_level=True,
        has_complete_conditions=False,
        limitations=[lim_non_blocking],
    )
    assert mode_partial_cond == Stage5InferenceMode.PARTIAL_CONDITIONAL_INFERENCE
    assert mode_partial_cond.value == "partial_conditional_inference"
    assert _derive_decision_status(mode_partial_cond).value == "provisional"

    mode_cond = resolve_inference_mode(
        has_direct_conflict=False,
        has_timepoint=True,
        has_oxygen_level=True,
        has_complete_conditions=True,
        limitations=[],
    )
    assert mode_cond.value == SchemaInferenceMode.CONDITIONAL_INFERENCE.value
    assert _derive_decision_status(mode_cond).value == "accepted"

    mode_abstention = resolve_inference_mode(
        has_direct_conflict=True,
        has_timepoint=True,
        has_oxygen_level=True,
        has_complete_conditions=True,
        limitations=[],
    )
    assert mode_abstention.value == SchemaInferenceMode.HARD_ABSTENTION.value
    assert _derive_decision_status(mode_abstention).value == "abstained"

    assert build_pilot_analysis_from_sources(pilot_id="empty_pilot") is None

    pilot = build_pilot_analysis_from_sources(
        pilot_id="pilot_dedup",
        il1_hypoxia_output={
            "hypotheses": ["H_SHARED", "H_SHARED"],
            "pathways": ["P_SHARED", "P_SHARED"],
            "notes": ["note A"],
        },
        bifurcation_output={
            "hypotheses": ["H_SHARED", "H_BIF"],
            "pathways": ["P_SHARED", "P_BIF"],
            "notes": ["note B"],
        },
    )
    assert pilot is not None
    assert pilot.pilot_hypotheses == ("H_SHARED", "H_BIF")
    assert pilot.pilot_pathways == ("P_SHARED", "P_BIF")

    core_out = run_isolated_core_evaluation(
        core_hypotheses=["H_CORE"],
        has_direct_conflict=False,
        has_timepoint=True,
        has_oxygen_level=True,
        has_complete_conditions=False,
        limitations=[lim_non_blocking],
    )
    assert core_out.core.mode.value == "partial_conditional_inference"
    assert core_out.core.core_hypotheses == ("H_CORE",)
