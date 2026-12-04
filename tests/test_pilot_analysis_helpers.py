from __future__ import annotations

from hypothesis_engine_v0_1.stage5_governance_and_pilot import (
    CoreEngineOutput,
    DecisionStatus,
    EngineResponse,
    InferenceMode,
    PilotAnalysis,
    aggregate_pilot_analyses,
    finalize_filtered_pilot_analysis,
)


def test_finalize_filtered_pilot_analysis_filters_without_mutating() -> None:
    original = PilotAnalysis(
        pilot_id="pilot_1",
        pilot_hypotheses=("H_IL1_A", "H_OTHER_1", "H_IL1_A"),
        pilot_pathways=("P_HYP_1", "P_BASE_1"),
        notes=("note_a",),
        metadata={"sources": ["SRC_1", "SRC_2", "SRC_3"]},
    )

    filtered = finalize_filtered_pilot_analysis(
        original,
        include_sources=["SRC_1", "SRC_2"],
        exclude_sources=["SRC_2"],
        hypothesis_prefixes=("H_IL1_",),
        pathway_prefixes=("P_HYP_",),
    )

    assert filtered.pilot_hypotheses == ("H_IL1_A",)
    assert filtered.pilot_pathways == ("P_HYP_1",)
    assert filtered.metadata["sources"] == ["SRC_1"]
    assert original.pilot_hypotheses == ("H_IL1_A", "H_OTHER_1", "H_IL1_A")
    assert original.metadata["sources"] == ["SRC_1", "SRC_2", "SRC_3"]


def test_aggregate_pilot_analyses_and_core_isolation() -> None:
    p1 = PilotAnalysis(
        pilot_id="sub_a",
        pilot_hypotheses=("H1", "H2"),
        pilot_pathways=("PW1",),
        notes=("n1",),
        metadata={"sources": ["S1", "S2"]},
    )
    p2 = PilotAnalysis(
        pilot_id="sub_b",
        pilot_hypotheses=("H2", "H3"),
        pilot_pathways=("PW1", "PW2"),
        notes=("n1", "n2"),
        metadata={"sources": ["S2", "S3"]},
    )

    assert aggregate_pilot_analyses("empty_agg", []) is None

    agg = aggregate_pilot_analyses("merged_pilot", [p1, None, p2])
    assert agg is not None
    assert agg.pilot_id == "merged_pilot"
    assert agg.pilot_hypotheses == ("H1", "H2", "H3")
    assert agg.pilot_pathways == ("PW1", "PW2")
    assert agg.notes == ("n1", "n2")
    assert agg.metadata["aggregated_pilot_ids"] == ["sub_a", "sub_b"]
    assert agg.metadata["pilot_count"] == 2
    assert agg.metadata["sources"] == ["S1", "S2", "S3"]

    core = CoreEngineOutput(
        mode=InferenceMode.CONDITIONAL_INFERENCE,
        decision_status=DecisionStatus.ACCEPTED,
        core_hypotheses=("CORE_H1",),
    )
    resp = EngineResponse(core=core, pilot_result=agg)
    assert resp.core.mode == InferenceMode.CONDITIONAL_INFERENCE
    assert resp.core.decision_status == DecisionStatus.ACCEPTED
    assert resp.core.core_hypotheses == ("CORE_H1",)
    assert resp.pilot_result == agg
    dumped = resp.to_dict()
    assert "pilot_id" not in dumped
    assert dumped["pilot_result"]["pilot_id"] == "merged_pilot"
