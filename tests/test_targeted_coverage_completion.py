"""Targeted unit tests covering uncovered lines and branches across
hypothesis_engine_v0_1/engine.py, hypothesis_engine_v0_1/stage5_governance_and_pilot.py,
and hypothesis_engine_v0_1/scoring_rules.py.
"""

from types import SimpleNamespace

from hypothesis_engine_v0_1.engine import (
    _build_discriminating_measurements,
    _resolve_hypothesis_title,
    _resolve_rule_set_version,
    _resolve_status_precedence,
)
from hypothesis_engine_v0_1.schemas import (
    DataStatus,
    DataType,
    HypothesisEngineInput,
    ProgramStatus,
    TargetSpec,
)
from hypothesis_engine_v0_1.scoring_rules import policy_from_rules_bundle
from hypothesis_engine_v0_1.stage5_governance_and_pilot import (
    PilotAnalysis,
    aggregate_pilot_analyses,
    filter_pilot_analysis,
    finalize_filtered_pilot_analysis,
    merge_pilot_analyses,
)


def _make_target() -> TargetSpec:
    fields = TargetSpec.model_fields
    kwargs = {}
    for name, field_info in fields.items():
        if field_info.is_required():
            ann = str(field_info.annotation)
            if "list" in ann.lower() or "tuple" in ann.lower():
                kwargs[name] = []
            elif "dict" in ann.lower():
                kwargs[name] = {}
            else:
                kwargs[name] = f"test_{name}"
    return TargetSpec(**kwargs)


def _make_payload(
    *,
    data_type: DataType = DataType.BULK_RNA_SEQ,
    cell_composition_changed: bool | None = None,
) -> HypothesisEngineInput:
    return HypothesisEngineInput(
        query_id="Q_001",
        target=_make_target(),
        sample_id="SAMPLE_001",
        data_type=data_type,
        cell_composition_changed=cell_composition_changed,
    )


# ---------------------------------------------------------------------------
# hypothesis_engine_v0_1/engine.py
# ---------------------------------------------------------------------------


def test_resolve_status_precedence_skips_unknown_status_keys():
    known_member = next(iter(DataStatus))
    bundle = SimpleNamespace(
        status_precedence={
            "UNKNOWN_STATUS_KEY": 99,
            known_member.value: 10,
        }
    )
    resolved = _resolve_status_precedence(bundle)
    assert resolved[known_member] == 10
    assert len(resolved) >= 1


def test_resolve_hypothesis_title_handles_non_mapping_and_blank_mapping_titles():
    bundle_non_mapping = SimpleNamespace(hypotheses={"H1": "not-a-mapping-or-spec"})
    assert _resolve_hypothesis_title("H1", bundle_non_mapping) == _resolve_hypothesis_title(
        "H1", None
    )

    bundle_blank_mapping = SimpleNamespace(hypotheses={"H1": {"title": "   "}})
    assert _resolve_hypothesis_title("H1", bundle_blank_mapping) == _resolve_hypothesis_title(
        "H1", None
    )

    bundle_valid_mapping = SimpleNamespace(hypotheses={"H1": {"title": "  Custom Title  "}})
    assert _resolve_hypothesis_title("H1", bundle_valid_mapping) == "Custom Title"


def test_resolve_rule_set_version_falls_back_when_governance_is_none():
    bundle_no_gov = SimpleNamespace(governance=None)
    assert _resolve_rule_set_version(bundle_no_gov) == _resolve_rule_set_version(None)


def test_build_discriminating_measurements_skips_spec_without_prog_key():
    spec_no_key = SimpleNamespace(
        measurement_id="M_SKIP",
        measurement="Skipped measurement",
        recommended_assays=["qPCR"],
        discriminates=["H1"],
        rationale="No program key configured",
        always=False,
        when_bulk_and_composition_unknown_or_changed=False,
        when_nfkb_not_both_up=False,
        when_program_not_up="",
    )
    bundle = SimpleNamespace(discriminating_measurements=[spec_no_key])
    items = _build_discriminating_measurements(_make_payload(), {}, rules_bundle=bundle)
    assert items == []


def test_build_discriminating_measurements_fallback_when_bundle_specs_missing():
    payload = _make_payload(data_type=DataType.BULK_RNA_SEQ, cell_composition_changed=None)
    statuses = {
        "HIF_PROGRAM": ProgramStatus.NOT_MEASURED,
        "NFKB_ACTIVITY": ProgramStatus.UP,
        "NFKB_TARGET_PROGRAM": ProgramStatus.DOWN,
        "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM": ProgramStatus.NOT_MEASURED,
    }
    items = _build_discriminating_measurements(payload, statuses, rules_bundle=None)
    ids = [item.measurement_id for item in items]
    assert ids == [
        "M_CELL_COMPOSITION",
        "M_HIF_PROGRAM",
        "M_NFKB_PROGRAM",
        "M_ORTHOGONAL_STATE",
        "M_PATHWAY_PERTURBATION",
    ]
    assert [item.priority for item in items] == [1, 2, 3, 4, 5]


def test_build_discriminating_measurements_fallback_when_all_programs_satisfied():
    payload = _make_payload(data_type=DataType.BULK_RNA_SEQ, cell_composition_changed=True)
    statuses = {
        "HIF_PROGRAM": ProgramStatus.UP,
        "NFKB_ACTIVITY": ProgramStatus.UP,
        "NFKB_TARGET_PROGRAM": ProgramStatus.UP,
        "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM": ProgramStatus.UP,
    }
    bundle = SimpleNamespace(discriminating_measurements=[])
    items = _build_discriminating_measurements(payload, statuses, rules_bundle=bundle)
    assert [item.measurement_id for item in items] == ["M_PATHWAY_PERTURBATION"]
    assert items[0].priority == 1


# ---------------------------------------------------------------------------
# hypothesis_engine_v0_1/stage5_governance_and_pilot.py
# ---------------------------------------------------------------------------


def test_filter_pilot_analysis_excludes_source_plain_notes_and_missing_sources_key():
    pilot = PilotAnalysis(
        pilot_id="P1",
        pilot_hypotheses=("H1_A", "H2_B"),
        pilot_pathways=("PWY_1",),
        notes=("Plain note without brackets", "[SRC_EX] Excluded note", "[SRC_OK] Kept note"),
        metadata={"SRC_EX_context": {"x": 1}, "SRC_OK_context": {"y": 2}},
    )
    filtered = filter_pilot_analysis(
        pilot,
        exclude_sources=["SRC_EX"],
    )
    assert filtered.notes == (
        "Plain note without brackets",
        "[SRC_EX] Excluded note",
        "[SRC_OK] Kept note",
    )
    assert "sources" not in filtered.metadata
    assert "SRC_EX_context" not in filtered.metadata
    assert filtered.metadata["SRC_OK_context"] == {"y": 2}


def test_merge_pilot_analyses_non_list_sources_duplicate_sources_and_empty_sources():
    p1 = PilotAnalysis(
        pilot_id="P1",
        pilot_hypotheses=("H1",),
        pilot_pathways=("PWY1",),
        notes=("n1",),
        metadata={"sources": ["S1", "S1"], "custom": "v1"},
    )
    p2 = PilotAnalysis(
        pilot_id="P2",
        pilot_hypotheses=("H2",),
        pilot_pathways=("PWY2",),
        notes=("n2",),
        metadata={"sources": "not-a-sequence", "custom": "v2"},
    )
    merged = merge_pilot_analyses("MERGED_1", [p1, p2])
    assert merged is not None
    assert merged.metadata["sources"] == ["S1"]
    assert merged.metadata["custom"] == "v2"

    p_no_src = PilotAnalysis(
        pilot_id="P3",
        pilot_hypotheses=("H3",),
        pilot_pathways=("PWY3",),
        notes=(),
        metadata={},
    )
    merged_no_src = merge_pilot_analyses("MERGED_2", [p_no_src])
    assert merged_no_src is not None
    assert "sources" not in merged_no_src.metadata


def test_finalize_filtered_pilot_analysis_prefixes_none_and_non_list_sources():
    pilot = PilotAnalysis(
        pilot_id="P1",
        pilot_hypotheses=("H1", "H2"),
        pilot_pathways=("PWY1",),
        notes=(),
        metadata={"sources": "raw_string_not_list"},
    )
    finalized = finalize_filtered_pilot_analysis(
        pilot,
        hypothesis_prefixes=None,
        pathway_prefixes=None,
    )
    assert finalized.pilot_hypotheses == ("H1", "H2")
    assert finalized.pilot_pathways == ("PWY1",)
    assert finalized.metadata["sources"] == "raw_string_not_list"


def test_aggregate_pilot_analyses_non_list_sources_and_empty_sources():
    a1 = PilotAnalysis(
        pilot_id="A1",
        pilot_hypotheses=("H1",),
        pilot_pathways=("PWY1",),
        notes=("note1",),
        metadata={"sources": "invalid_non_sequence"},
    )
    agg = aggregate_pilot_analyses("AGG_1", [a1])
    assert agg is not None
    assert "sources" not in agg.metadata
    assert agg.metadata["pilot_count"] == 1
    assert agg.metadata["aggregated_pilot_ids"] == ["A1"]


# ---------------------------------------------------------------------------
# hypothesis_engine_v0_1/scoring_rules.py
# ---------------------------------------------------------------------------


def test_resolve_scoring_policy_when_source_weights_is_none_or_empty():
    bundle = SimpleNamespace(
        scoring_policy=SimpleNamespace(
            source_weights={"curated": 2.5},
            default_source_weight=1.2,
            contradiction_penalty=0.5,
        )
    )
    policy_none = policy_from_rules_bundle(bundle, source_weights=None)
    assert policy_none.source_weights == {"curated": 2.5}

    policy_empty = policy_from_rules_bundle(bundle, source_weights={})
    assert policy_empty.source_weights == {"curated": 2.5}
