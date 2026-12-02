from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from types import SimpleNamespace
from pathlib import Path
from typing import Any

import pytest

from hypothesis_engine_v0_1.engine import run_hypothesis_engine
from hypothesis_engine_v0_1.schemas import (
    BiologicalContext,
    ConditionContext,
    EvidenceRecord,
    HypothesisEngineInput,
    MeasurementLevel,
    Observation,
    ProgramPanel,
    SignalDirection,
    StudyDesignContext,
    TargetSpec,
)
from hypothesis_engine_v0_1.scoring_rules import (
    ScoringPolicy,
    WeightedObservation,
    evaluate_weighted_hypothesis,
)
from bioos.engine_bridge import run_engine_to_bioos_export
from bioos.results_export import ExportConfig


def _first_level(*candidates: str) -> MeasurementLevel:
    for name in candidates:
        if name in MeasurementLevel.__members__:
            return MeasurementLevel[name]
    return next(iter(MeasurementLevel))


def _first_direction(*candidates: str) -> SignalDirection:
    for name in candidates:
        if name in SignalDirection.__members__:
            return SignalDirection[name]
    return next(iter(SignalDirection))


def _build_evidence_record(preferred: dict[str, Any]) -> EvidenceRecord:
    fields = getattr(EvidenceRecord, "model_fields", None) or {}
    kwargs: dict[str, Any] = {}
    for name, info in fields.items():
        if name in preferred:
            kwargs[name] = preferred[name]
        elif info.is_required():
            ann_str = str(info.annotation)
            if "bool" in ann_str:
                kwargs[name] = False
            elif "int" in ann_str:
                kwargs[name] = 0
            elif "float" in ann_str:
                kwargs[name] = 0.0
            elif "list" in ann_str:
                kwargs[name] = []
            elif "dict" in ann_str:
                kwargs[name] = {}
            else:
                kwargs[name] = "default"
    return EvidenceRecord(**kwargs)


def _build_macrophage_panels() -> tuple[ProgramPanel, ProgramPanel, ProgramPanel, ProgramPanel]:
    nfkb_act = ProgramPanel(
        program_id="panel_nfkb_act",
        core_markers=["RELA", "NFKB1"],
        supporting_markers=["NFKBIA"],
    )
    nfkb_tgt = ProgramPanel(
        program_id="panel_nfkb_tgt",
        core_markers=["TNF", "IL1B"],
        supporting_markers=["CCL2"],
    )
    hif_panel = ProgramPanel(
        program_id="panel_hif",
        core_markers=["HIF1A", "EPAS1"],
        supporting_markers=["VEGFA", "LDHA"],
    )
    ortho_panel = ProgramPanel(
        program_id="panel_ortho",
        core_markers=["MRC1", "ARG1"],
        supporting_markers=["CD163"],
    )
    return nfkb_act, nfkb_tgt, hif_panel, ortho_panel


def _build_macrophage_context(timepoint: str = "24h", oxygen: str = "1%") -> BiologicalContext:
    return BiologicalContext(
        organism="Homo sapiens",
        cell_type="macrophage",
        tissue="lung",
        timepoint=timepoint,
        condition=ConditionContext(
            oxygen=oxygen,
            oxygen_level=oxygen,
            duration=timepoint,
            stimulus="hypoxia",
        ),
        study_design=StudyDesignContext(
            design="case_control",
            control="normoxia",
            replicates=3,
        ),
    )


def _assert_manifest_and_export_file(
    export_result: Any,
    export_path: Path,
    tmp_path: Path,
    expected_fmt: str = "json",
    expected_section: str = "pathways",
) -> None:
    assert export_path.exists()
    raw_text = export_path.read_text(encoding="utf-8")
    assert raw_text.strip()

    if expected_fmt == "json":
        exported_payload = json.loads(raw_text)
        assert isinstance(exported_payload, (dict, list))
    elif expected_fmt == "csv":
        with export_path.open("r", encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        assert len(rows) >= 1

    manifest = getattr(export_result, "manifest", None)
    assert manifest is not None

    manifest_dict = manifest.model_dump() if hasattr(manifest, "model_dump") else dict(vars(manifest))
    assert isinstance(manifest_dict, dict)
    assert len(manifest_dict) > 0

    for key, val in manifest_dict.items():
        if key in ("format", "fmt"):
            assert val == expected_fmt
        elif key == "section":
            assert val == expected_section
        elif key in ("output_path", "export_path", "file_path", "path"):
            assert val is not None
            assert Path(str(val)).name == export_path.name
        elif key in ("record_count", "row_count", "item_count", "num_records", "num_rows"):
            assert isinstance(val, int) and val >= 1

    manifest_path = getattr(export_result, "manifest_path", None)
    if manifest_path:
        m_file = Path(manifest_path)
        assert m_file.exists()
        m_data = json.loads(m_file.read_text(encoding="utf-8"))
        assert isinstance(m_data, dict)
        for key, expected_val in manifest_dict.items():
            if key in m_data:
                assert m_data[key] == expected_val

    manifest_candidates = [
        p for p in tmp_path.iterdir()
        if p.is_file() and p != export_path and "manifest" in p.name.lower()
    ]
    if manifest_candidates:
        manifest_json = json.loads(manifest_candidates[0].read_text(encoding="utf-8"))
        assert isinstance(manifest_json, dict)
        for key, expected_val in manifest_dict.items():
            if key in manifest_json:
                assert manifest_json[key] == expected_val


def test_hypothesis_engine_to_bioos_workflow_and_export(tmp_path: Path) -> None:
    target_level = _first_level("PROTEIN", "ACTIVITY", "PATHWAY", "NOT_SPECIFIED")
    obs_level = _first_level("TRANSCRIPT", "MRNA", "RNA", "EXPRESSION", "NOT_SPECIFIED")
    up_dir = _first_direction("UP", "INCREASED", "ACTIVATED", "POSITIVE")

    nfkb_act, nfkb_tgt, hif_panel, ortho_panel = _build_macrophage_panels()
    engine_input = HypothesisEngineInput(
        query_id="q_stat3_hypoxia_01",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="STAT3", level=target_level),
        context=_build_macrophage_context(),
        observations=[
            Observation(
                observation_id="obs_1",
                entity="STAT3",
                assay="rna_seq",
                level=obs_level,
                direction=up_dir,
                value=1.8,
                unit="log2FC",
                timepoint="24h",
            )
        ],
        evidence_records=[],
        model_prior_notes=[],
        nfkb_activity_panel=nfkb_act,
        nfkb_target_panel=nfkb_tgt,
        hif_panel=hif_panel,
        orthogonal_state_panel=ortho_panel,
        extra_panels=[],
    )

    engine_output = run_hypothesis_engine(engine_input, None)

    policy = ScoringPolicy(
        source_weights={"transcriptomics": 1.2},
        default_source_weight=1.0,
        conflict_penalty_factor=0.5,
        min_support_threshold=0.5,
    )
    trace = evaluate_weighted_hypothesis(
        [
            WeightedObservation(
                observation_id="obs_1",
                direction="support",
                confidence=0.9,
                source_type="transcriptomics",
            )
        ],
        policy,
        None,
    )

    group_name = "macrophage_inflammatory_axis"
    target_key = next(iter(engine_output.hypotheses.keys()), "STAT3")
    export_path = tmp_path / "bioos_export.json"

    workflow_result, export_result = run_engine_to_bioos_export(
        engine_output=engine_output,
        weights={"net_score": 0.8, "conflict_penalty": 0.2},
        group_mapping={"STAT3": group_name, target_key: group_name},
        export_config=ExportConfig(output_path=str(export_path), fmt="json"),
        scoring_traces_by_target={"STAT3": trace, target_key: trace},
        default_group=group_name,
    )

    assert engine_output.query_id == "q_stat3_hypoxia_01"
    assert len(workflow_result.targets) > 0
    _assert_manifest_and_export_file(export_result, export_path, tmp_path, expected_fmt="json")


@pytest.mark.parametrize("fmt", ["json", "csv"])
def test_export_format_manifest_parity(tmp_path: Path, fmt: str) -> None:
    target_level = _first_level("PROTEIN", "ACTIVITY", "PATHWAY", "NOT_SPECIFIED")
    obs_level = _first_level("TRANSCRIPT", "MRNA", "RNA", "EXPRESSION", "NOT_SPECIFIED")
    up_dir = _first_direction("UP", "INCREASED", "ACTIVATED", "POSITIVE")

    nfkb_act, nfkb_tgt, hif_panel, ortho_panel = _build_macrophage_panels()
    engine_input = HypothesisEngineInput(
        query_id=f"q_fmt_parity_{fmt}",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="STAT3", level=target_level),
        context=_build_macrophage_context(),
        observations=[
            Observation(
                observation_id="obs_fmt_1",
                entity="STAT3",
                assay="rna_seq",
                level=obs_level,
                direction=up_dir,
                value=1.5,
                unit="log2FC",
                timepoint="24h",
            )
        ],
        evidence_records=[],
        model_prior_notes=[],
        nfkb_activity_panel=nfkb_act,
        nfkb_target_panel=nfkb_tgt,
        hif_panel=hif_panel,
        orthogonal_state_panel=ortho_panel,
        extra_panels=[],
    )

    engine_output = run_hypothesis_engine(engine_input, None)
    policy = ScoringPolicy(
        source_weights={"transcriptomics": 1.1},
        default_source_weight=1.0,
        conflict_penalty_factor=0.5,
        min_support_threshold=0.5,
    )
    trace = evaluate_weighted_hypothesis(
        [
            WeightedObservation(
                observation_id="obs_fmt_1",
                direction="support",
                confidence=0.85,
                source_type="transcriptomics",
            )
        ],
        policy,
        None,
    )

    group_name = "macrophage_inflammatory_axis"
    target_key = next(iter(engine_output.hypotheses.keys()), "STAT3")
    export_path = tmp_path / f"bioos_export_{fmt}.{fmt}"

    workflow_result, export_result = run_engine_to_bioos_export(
        engine_output=engine_output,
        weights={"net_score": 0.8, "conflict_penalty": 0.2},
        group_mapping={"STAT3": group_name, target_key: group_name},
        export_config=ExportConfig(output_path=str(export_path), fmt=fmt),  # type: ignore[arg-type]
        scoring_traces_by_target={"STAT3": trace, target_key: trace},
        default_group=group_name,
    )

    assert len(workflow_result.targets) > 0
    _assert_manifest_and_export_file(export_result, export_path, tmp_path, expected_fmt=fmt)


def test_macrophage_functional_state_conflict_scenario(tmp_path: Path) -> None:
    obs_level = _first_level("TRANSCRIPT", "MRNA", "RNA", "EXPRESSION", "NOT_SPECIFIED")
    up_dir = _first_direction("UP", "INCREASED", "ACTIVATED", "POSITIVE")
    down_dir = _first_direction("DOWN", "DECREASED", "INHIBITED", "NEGATIVE")

    nfkb_act, nfkb_tgt, hif_panel, ortho_panel = _build_macrophage_panels()
    ev_support = _build_evidence_record(
        {
            "evidence_id": "ev_support_1",
            "source_id": "src_rnaseq_01",
            "entity": "IL6",
            "direction": "support",
            "source_type": "transcriptomics",
            "confidence": 0.85,
            "claim_summary": "IL6 transcript upregulated in hypoxic macrophages",
        }
    )
    ev_contradict = _build_evidence_record(
        {
            "evidence_id": "ev_contradict_1",
            "source_id": "src_prot_01",
            "entity": "IL6",
            "direction": "contradict",
            "source_type": "proteomics",
            "confidence": 0.80,
            "claim_summary": "IL6 protein level decreased under matched hypoxia",
        }
    )

    engine_input = HypothesisEngineInput(
        query_id="q_macrophage_conflict_02",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=obs_level),
        context=_build_macrophage_context(),
        observations=[
            Observation(
                observation_id="obs_il6_up",
                entity="IL6",
                assay="rna_seq",
                level=obs_level,
                direction=up_dir,
                value=2.4,
                unit="log2FC",
                timepoint="24h",
            ),
            Observation(
                observation_id="obs_il6_down",
                entity="IL6",
                assay="proteomics",
                level=obs_level,
                direction=down_dir,
                value=-1.9,
                unit="log2FC",
                timepoint="24h",
            ),
        ],
        evidence_records=[ev_support, ev_contradict],
        model_prior_notes=[],
        nfkb_activity_panel=nfkb_act,
        nfkb_target_panel=nfkb_tgt,
        hif_panel=hif_panel,
        orthogonal_state_panel=ortho_panel,
        extra_panels=[],
    )

    engine_output = run_hypothesis_engine(engine_input, None)

    policy = ScoringPolicy(
        source_weights={"transcriptomics": 1.1, "proteomics": 1.0},
        default_source_weight=1.0,
        conflict_penalty_factor=0.5,
        min_support_threshold=0.5,
    )
    conflict_trace = evaluate_weighted_hypothesis(
        [
            WeightedObservation(
                observation_id="obs_il6_up",
                direction="support",
                confidence=0.85,
                source_type="transcriptomics",
            ),
            WeightedObservation(
                observation_id="obs_il6_down",
                direction="contradict",
                confidence=0.80,
                source_type="proteomics",
            ),
        ],
        policy,
        None,
    )
    assert conflict_trace.conflict_penalty > 0.0

    group_name = "macrophage_polarization_state"
    target_key = next(iter(engine_output.hypotheses.keys()), "IL6")
    export_path = tmp_path / "conflict_export.json"

    workflow_result, export_result = run_engine_to_bioos_export(
        engine_output=engine_output,
        weights={"net_score": 0.8, "conflict_penalty": 0.2},
        group_mapping={"IL6": group_name, target_key: group_name},
        export_config=ExportConfig(output_path=str(export_path), fmt="json"),
        scoring_traces_by_target={"IL6": conflict_trace, target_key: conflict_trace},
        default_group=group_name,
    )

    assert engine_output.query_id == "q_macrophage_conflict_02"
    assert len(workflow_result.targets) > 0
    _assert_manifest_and_export_file(export_result, export_path, tmp_path)


def test_macrophage_missing_marker_scenario(tmp_path: Path) -> None:
    obs_level = _first_level("TRANSCRIPT", "MRNA", "RNA", "EXPRESSION", "NOT_SPECIFIED")
    up_dir = _first_direction("UP", "INCREASED", "ACTIVATED", "POSITIVE")

    nfkb_act, nfkb_tgt, hif_panel, ortho_panel = _build_macrophage_panels()
    engine_input = HypothesisEngineInput(
        query_id="q_macrophage_missing_marker_03",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="CXCL10", level=obs_level),
        context=BiologicalContext(
            organism="Homo sapiens",
            cell_type="macrophage",
            tissue=None,
            timepoint=None,
            condition=ConditionContext(
                oxygen=None,
                oxygen_level=None,
                duration=None,
                stimulus="hypoxia",
            ),
            study_design=StudyDesignContext(
                design="case_control",
                control="normoxia",
                replicates=2,
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_sparse_1",
                entity="HIF1A",
                assay="rna_seq",
                level=obs_level,
                direction=up_dir,
                value=1.2,
                unit="log2FC",
                timepoint=None,
            )
        ],
        evidence_records=[],
        model_prior_notes=[],
        nfkb_activity_panel=nfkb_act,
        nfkb_target_panel=nfkb_tgt,
        hif_panel=hif_panel,
        orthogonal_state_panel=ortho_panel,
        extra_panels=[],
    )

    engine_output = run_hypothesis_engine(engine_input, None)

    policy = ScoringPolicy(
        source_weights={"transcriptomics": 1.0},
        default_source_weight=1.0,
        conflict_penalty_factor=0.5,
        min_support_threshold=0.5,
    )
    sparse_trace = evaluate_weighted_hypothesis(
        [
            WeightedObservation(
                observation_id="obs_sparse_1",
                direction="support",
                confidence=0.4,
                source_type="transcriptomics",
            )
        ],
        policy,
        None,
    )

    group_name = "macrophage_sparse_context"
    target_key = next(iter(engine_output.hypotheses.keys()), "CXCL10")
    export_path = tmp_path / "missing_marker_export.json"

    workflow_result, export_result = run_engine_to_bioos_export(
        engine_output=engine_output,
        weights={"net_score": 0.8, "conflict_penalty": 0.2},
        group_mapping={"CXCL10": group_name, target_key: group_name},
        export_config=ExportConfig(output_path=str(export_path), fmt="json"),
        scoring_traces_by_target={"CXCL10": sparse_trace, target_key: sparse_trace},
        default_group=group_name,
    )

    assert engine_output.query_id == "q_macrophage_missing_marker_03"
    assert len(workflow_result.targets) > 0
    _assert_manifest_and_export_file(export_result, export_path, tmp_path)


@dataclass
class _PlainHypothesisItem:
    hypothesis_id: str
    score: float
    pathway: str
    decision_status: str


@dataclass
class _LegacyWorkflowShim:
    targets: list[dict[str, object]]
    pathways: list[dict[str, object]]
    summary: dict[str, object]


class _UnstructuredObj:
    __slots__ = ()


def test_engine_bridge_fallback_branches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import bioos.engine_bridge as bridge_mod

    assert bridge_mod._as_dict({"a": 1}) == {"a": 1}
    assert bridge_mod._as_dict(SimpleNamespace(x=2, y="ok")) == {"x": 2, "y": "ok"}
    assert bridge_mod._as_dict(_UnstructuredObj()) == {}

    class _AltWorkflowResult:
        model_fields = {"targets": None, "pathways": None, "summary": None}

        def __init__(self, targets=None, pathways=None, summary=None) -> None:
            self.targets = targets or []
            self.pathways = pathways or []
            self.summary = summary

    monkeypatch.setattr(bridge_mod.results_export_mod, "TargetPathwayWorkflowResult", _AltWorkflowResult, raising=False)

    shim_with_fields = _LegacyWorkflowShim(
        targets=[{"target_id": "STAT3", "score": 0.9}],
        pathways=[{"pathway": "axis_a", "score": 0.9}],
        summary={"count": 1},
    )
    coerced_fields = bridge_mod._coerce_for_export_workflow_result(shim_with_fields)  # type: ignore[arg-type]
    assert isinstance(coerced_fields, _AltWorkflowResult)
    assert coerced_fields.targets == shim_with_fields.targets

    coerced_empty = bridge_mod._coerce_for_export_workflow_result(SimpleNamespace())  # type: ignore[arg-type]
    assert isinstance(coerced_empty, _AltWorkflowResult)
    assert coerced_empty.targets == []

    seq_engine_output = SimpleNamespace(
        mode="conditional_inference",
        hypotheses=[
            _PlainHypothesisItem(
                hypothesis_id="H_STAT3",
                score=0.75,
                pathway="axis_a",
                decision_status="SUPPORTED",
            ),
            {"score": 0.4, "group": "axis_b", "evidence_conflict": True},
        ],
    )
    records = bridge_mod.adapt_engine_outputs_to_workflow_records(
        engine_output=seq_engine_output,
        scoring_traces_by_target={"H_STAT3": {"net_score": 0.9, "conflict_penalty": 0.1}},
        default_group="fallback_group",
    )
    assert [r["target_id"] for r in records] == ["H_STAT3", "hyp_1"]
    assert records[0]["metrics"]["net_score"] == 0.9
    assert records[1]["metrics"]["conflict_penalty"] == 1.0
    assert records[1]["group"] == "axis_b"

    def _fake_prioritize(*, records, weights, group_mapping, default_group):
        return _LegacyWorkflowShim(
            targets=[{"target_id": r["target_id"], "group": r["group"], "score": r["metrics"]["net_score"]} for r in records],
            pathways=[{"group": default_group, "count": len(records)}],
            summary={"total_targets": len(records)},
        )

    export_path = tmp_path / "fallback_bridge_export.json"
    monkeypatch.setattr(bridge_mod, "prioritize_and_aggregate_targets", _fake_prioritize)
    monkeypatch.setattr(
        bridge_mod,
        "export_workflow_result",
        lambda wf, config: SimpleNamespace(
            manifest=SimpleNamespace(format=config.fmt, output_path=str(export_path), record_count=len(wf.targets)),
            manifest_path=None,
        ),
    )
    export_path.write_text(json.dumps({"ok": True}), encoding="utf-8")

    wf_res, exp_res = run_engine_to_bioos_export(
        engine_output=seq_engine_output,
        weights={"net_score": 1.0},
        group_mapping={"H_STAT3": "axis_a"},
        export_config=ExportConfig(output_path=str(export_path), fmt="json"),
        default_group="fallback_group",
    )
    assert len(wf_res.targets) == 2
    _assert_manifest_and_export_file(exp_res, export_path, tmp_path, expected_fmt="json")
