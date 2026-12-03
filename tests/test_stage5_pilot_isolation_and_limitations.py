from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.stage5_governance_and_pilot import (
    DecisionStatus,
    InferenceMode,
    Limitation,
    PilotAnalysis,
    build_pilot_analysis_from_sources,
    resolve_inference_mode,
    run_isolated_core_evaluation,
)


def test_blocks_conditional_inference_prevents_conditional_mode() -> None:
    limitation = Limitation(
        limitation_id="L001",
        text="Unknown timepoint.",
        affects_mode=True,
        blocks_conditional_inference=True,
        severity="moderate",
    )

    mode = resolve_inference_mode(
        has_direct_conflict=False,
        has_timepoint=True,
        has_oxygen_level=True,
        has_complete_conditions=True,
        limitations=(limitation,),
    )

    assert mode != InferenceMode.CONDITIONAL_INFERENCE
    assert mode == InferenceMode.PARTIAL_CONDITIONAL_INFERENCE


def test_non_blocking_limitation_keeps_conditional_inference() -> None:
    limitation = Limitation(
        limitation_id="L002",
        text="Minor batch note without blocking inference.",
        affects_mode=False,
        blocks_conditional_inference=False,
        severity="low",
    )

    mode = resolve_inference_mode(
        has_direct_conflict=False,
        has_timepoint=True,
        has_oxygen_level=True,
        has_complete_conditions=True,
        limitations=(limitation,),
    )

    assert mode == InferenceMode.CONDITIONAL_INFERENCE


def test_direct_conflict_triggers_hard_abstention_even_with_limitation() -> None:
    limitation = Limitation(
        limitation_id="L001",
        text="Unknown timepoint.",
        affects_mode=True,
        blocks_conditional_inference=True,
        severity="moderate",
    )

    mode = resolve_inference_mode(
        has_direct_conflict=True,
        has_timepoint=True,
        has_oxygen_level=True,
        has_complete_conditions=True,
        limitations=(limitation,),
    )

    assert mode == InferenceMode.HARD_ABSTENTION


def test_missing_timepoint_or_oxygen_returns_weak_inference() -> None:
    assert (
        resolve_inference_mode(
            has_direct_conflict=False,
            has_timepoint=False,
            has_oxygen_level=True,
            has_complete_conditions=True,
        )
        == InferenceMode.WEAK_INFERENCE
    )
    assert (
        resolve_inference_mode(
            has_direct_conflict=False,
            has_timepoint=True,
            has_oxygen_level=False,
            has_complete_conditions=True,
        )
        == InferenceMode.WEAK_INFERENCE
    )


def test_pilot_is_isolated_in_pilot_result_and_does_not_alter_core_decision() -> None:
    pilot = build_pilot_analysis_from_sources(
        pilot_id="il1_bifurcation_pilot_v1",
        il1_hypoxia_output={
            "hypotheses": ["H_PILOT_IL1_HYPOXIA"],
            "pathways": ["il1_pathway"],
            "notes": ["Exploratory IL-1 branch"],
        },
        bifurcation_output={
            "hypotheses": ["H_PILOT_BIFURCATION"],
            "pathways": ["bifurcation_branch"],
        },
        context_bridge_output={
            "context_summary": {"tissue": "lung", "donor": "ex_vivo"},
        },
    )
    assert isinstance(pilot, PilotAnalysis)

    response = run_isolated_core_evaluation(
        core_hypotheses=["H_CORE_IL6_HYPOXIA"],
        has_direct_conflict=False,
        has_timepoint=True,
        has_oxygen_level=True,
        has_complete_conditions=True,
        limitations=(),
        bundle_hash="067355ae1a7513722c66cf247be6e9bba13abfc4222b6ba8506b6b93c14ee730",
        pilot_analysis=pilot,
    )

    serialized = response.to_dict()

    assert response.core.mode == InferenceMode.CONDITIONAL_INFERENCE
    assert response.core.decision_status == DecisionStatus.ACCEPTED
    assert "il1_pathway" not in serialized
    assert "pilot_hypotheses" not in serialized
    assert serialized["pilot_result"]["pilot_id"] == "il1_bifurcation_pilot_v1"
    assert "il1_pathway" in serialized["pilot_result"]["pilot_pathways"]
    assert "H_PILOT_IL1_HYPOXIA" in serialized["pilot_result"]["pilot_hypotheses"]


def test_pilot_absent_returns_none_pilot_result() -> None:
    response = run_isolated_core_evaluation(
        core_hypotheses=["H_CORE_IL6_HYPOXIA"],
        pilot_analysis=None,
    )
    assert response.pilot_result is None
    assert response.to_dict()["pilot_result"] is None


@pytest.mark.parametrize(
    ("text", "expected_error"),
    [
        ("", "text must be non-empty"),
        ("   ", "text must be non-empty"),
    ],
)
def test_limitation_requires_non_empty_text(text: str, expected_error: str) -> None:
    with pytest.raises(ValueError, match=expected_error):
        Limitation(limitation_id="L999", text=text)


def test_filter_and_merge_pilot_analyses_preserve_isolation() -> None:
    from hypothesis_engine_v0_1.stage5_governance_and_pilot import (
        build_pilot_analysis_from_sources,
        filter_pilot_analysis,
        merge_pilot_analyses,
    )

    p1 = build_pilot_analysis_from_sources(
        pilot_id="pilot-1",
        il1_hypoxia_output={
            "hypotheses": ["H_IL1_A", "H_SHARED"],
            "pathways": ["P_IL1", "P_SHARED"],
            "notes": ["IL1 note"],
            "context_summary": {"o2": "1%"},
        },
        bifurcation_output={
            "hypotheses": ["H_BIF_B", "H_SHARED"],
            "pathways": ["P_BIF", "P_SHARED"],
            "notes": ["Bifurcation note"],
            "context_summary": {"branch": "high"},
        },
    )
    assert p1 is not None

    filtered = filter_pilot_analysis(
        p1,
        include_sources=["il1_hypoxia_pilot"],
        hypothesis_prefixes=("H_IL1", "H_SHARED"),
    )
    assert filtered.pilot_hypotheses == ("H_IL1_A", "H_SHARED")
    assert filtered.notes == ("[il1_hypoxia_pilot] IL1 note",)
    assert filtered.metadata["sources"] == ["il1_hypoxia_pilot"]
    assert "bifurcation_pilot_context" not in filtered.metadata
    assert filtered.metadata["isolated_from_core_decision"] is True

    p2 = build_pilot_analysis_from_sources(
        pilot_id="pilot-2",
        context_bridge_output={
            "hypotheses": ["H_BRIDGE", "H_SHARED"],
            "pathways": ["P_BRIDGE"],
            "notes": ["Bridge note"],
        },
    )
    merged = merge_pilot_analyses("pilot-merged", [filtered, p2])
    assert merged is not None
    assert merged.pilot_id == "pilot-merged"
    assert merged.pilot_hypotheses == ("H_IL1_A", "H_SHARED", "H_BRIDGE")
    assert merged.metadata["isolated_from_core_decision"] is True
    assert merge_pilot_analyses("empty", []) is None
