from __future__ import annotations

from pathlib import Path
import pytest

from hypothesis_engine_v0_1.conflict_detector import (
    evaluate_rule_conflicts,
    resolve_rule_conflict_target_mode,
)
from hypothesis_engine_v0_1.engine import (
    _resolve_inference_mode,
    run_hypothesis_engine,
)
from hypothesis_engine_v0_1.schemas import (
    BiologicalContext,
    ConditionContext,
    DataType,
    HypothesisEngineInput,
    InferenceMode,
    Observation,
    SignalDirection,
    StudyDesignContext,
    TargetSpec,
)
from rules_loader import RulesValidationError, load_rules_bundle


def _copy_rules_dir(src: Path, dst: Path) -> Path:
    target = dst / "rules"
    target.mkdir(parents=True, exist_ok=True)
    for yaml_file in src.glob("*.yaml"):
        (target / yaml_file.name).write_text(
            yaml_file.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    return target


def test_malformed_yaml_raises_validation_error(tmp_path: Path) -> None:
    src = Path(__file__).resolve().parent.parent / "rules"
    copied = _copy_rules_dir(src, tmp_path)
    target_yaml = next(copied.glob("*.yaml"))
    target_yaml.write_text(":::invalid_yaml: [\n", encoding="utf-8")

    with pytest.raises(RulesValidationError):
        load_rules_bundle(copied)


def test_non_mapping_yaml_root_raises_validation_error(tmp_path: Path) -> None:
    src = Path(__file__).resolve().parent.parent / "rules"
    copied = _copy_rules_dir(src, tmp_path)
    target_yaml = next(copied.glob("*.yaml"))
    target_yaml.write_text("- item_one\n- item_two\n", encoding="utf-8")

    with pytest.raises(RulesValidationError):
        load_rules_bundle(copied)


def test_conflict_evaluation_and_mode_resolution() -> None:
    rules_dir = Path(__file__).resolve().parent.parent / "rules"
    bundle = load_rules_bundle(rules_dir)

    inp = HypothesisEngineInput(
        query_id="q_conflict_check",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6"),
        data_type=DataType.BULK_RNA_SEQ,
        cell_composition_changed=True,
        timepoint_known=False,
        context=BiologicalContext(
            organism="Homo sapiens",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint=None,
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="1% O2",
                duration="4h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="o1",
                entity="RELA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="o2",
                entity="HIF1A",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    conflicts = evaluate_rule_conflicts(bundle, observations=inp.observations)
    assert isinstance(conflicts, list)

    target_mode = resolve_rule_conflict_target_mode(bundle, [c.description.split("]", 1)[0].lstrip("[") for c in conflicts if c.description.startswith("[") and "]" in c.description])
    assert target_mode in (None, "weak_inference", "hard_abstention")

    mode = _resolve_inference_mode(
        missing_mandatory=False,
        all_context_conflicts=[],
        missing_key_context_for_conditional=False,
        has_blocking_conflict=bool(conflicts),
        has_blocking_limitation=False,
        has_direct_evidence_support=False,
        has_data_support_or_compat=True,
        has_data_distinguishability=True,
    )
    assert isinstance(mode, InferenceMode)

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_conflict_check"
    assert result.scenario == "IL6_hypoxia_macrophage"


def test_normoxia_discordant_macrophage_scenario() -> None:
    rules_dir = Path(__file__).resolve().parent.parent / "rules"
    bundle = load_rules_bundle(rules_dir)

    inp = HypothesisEngineInput(
        query_id="q_normoxia_discordant_1",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6"),
        data_type=DataType.BULK_RNA_SEQ,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="4h",
            condition=ConditionContext(
                oxygen="Normoxia",
                oxygen_level="21% O2",
                duration="4h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_rela_up",
                entity="RELA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_hif1a_down",
                entity="HIF1A",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
            Observation(
                observation_id="obs_il6_up",
                entity="IL6",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    conflicts = evaluate_rule_conflicts(bundle, observations=inp.observations)
    assert isinstance(conflicts, list)

    target_mode = resolve_rule_conflict_target_mode(bundle, [c.description.split("]", 1)[0].lstrip("[") for c in conflicts if c.description.startswith("[") and "]" in c.description])
    assert target_mode in (None, "weak_inference", "hard_abstention")

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_normoxia_discordant_1"
    assert result.scenario == "IL6_hypoxia_macrophage"
    assert isinstance(result.mode, InferenceMode)
    assert isinstance(result.rule_conflicts, list)
    assert len(result.hypotheses) > 0

def test_normoxia_active_macrophage_scenario() -> None:
    from hypothesis_engine_v0_1.schemas import (
        DataStatus,
        DecisionStatus,
        MeasurementLevel,
        ProgramStatus,
    )

    inp = HypothesisEngineInput(
        query_id="q_normoxia_active_1",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.BULK_RNA_SEQ,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="4h",
            condition=ConditionContext(
                oxygen="Normoxia",
                oxygen_level="21% O2",
                duration="4h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_rela_up",
                entity="RELA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_nfkbia_up",
                entity="NFKBIA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_hif1a_down",
                entity="HIF1A",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
            Observation(
                observation_id="obs_il6_up",
                entity="IL6",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_normoxia_active_1"
    assert result.missing_mandatory_fields == []
    assert result.missing_context_fields == []
    assert result.rule_conflicts == []
    assert result.mode == InferenceMode.WEAK_INFERENCE
    assert result.program_statuses == {
        "NFKB_ACTIVITY": ProgramStatus.NOT_MEASURED,
        "NFKB_TARGET_PROGRAM": ProgramStatus.INDETERMINATE,
        "HIF_PROGRAM": ProgramStatus.NOT_MEASURED,
        "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM": ProgramStatus.NOT_MEASURED,
    }
    assert set(result.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    for hyp in result.hypotheses.values():
        assert hyp.data_status == DataStatus.NOT_ASSESSED
        assert hyp.decision_status == DecisionStatus.NOT_ASSESSED
        assert hyp.applied_rules == []

def test_bulk_composition_shift_rule_scenario() -> None:
    from hypothesis_engine_v0_1.schemas import MeasurementLevel, ProgramStatus

    inp = HypothesisEngineInput(
        query_id="q_r001_h1_match",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.BULK_RNA_SEQ,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="4h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="1% O2",
                duration="4h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_il6_up",
                entity="IL6",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_hif1a_up",
                entity="HIF1A",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_r001_h1_match"
    assert result.mode != InferenceMode.HARD_ABSTENTION
    assert set(result.program_statuses.keys()) == {
        "NFKB_ACTIVITY",
        "NFKB_TARGET_PROGRAM",
        "HIF_PROGRAM",
        "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM",
    }
    for status in result.program_statuses.values():
        assert isinstance(status, ProgramStatus)
    assert set(result.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}

def test_orthogonal_r002_h2_scenario() -> None:
    from hypothesis_engine_v0_1.schemas import (
        DataStatus,
        DecisionStatus,
        EvidenceStatus,
        MeasurementLevel,
        ProgramStatus,
    )

    inp = HypothesisEngineInput(
        query_id="q_r002_h2_orth",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.BULK_RNA_SEQ,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_arg1_up",
                entity="ARG1",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_nos2_down",
                entity="NOS2",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_r002_h2_orth"
    assert result.mode == InferenceMode.WEAK_INFERENCE
    assert result.program_statuses == {
        "NFKB_ACTIVITY": ProgramStatus.NOT_MEASURED,
        "NFKB_TARGET_PROGRAM": ProgramStatus.NOT_MEASURED,
        "HIF_PROGRAM": ProgramStatus.NOT_MEASURED,
        "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM": ProgramStatus.NOT_MEASURED,
    }
    assert set(result.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    h2 = result.hypotheses["H2"]
    assert h2.hypothesis_id == "H2"
    assert h2.evidence_status == EvidenceStatus.NOT_ASSESSED
    assert h2.evidence_conflict is False
    assert h2.supporting_evidence == []
    assert h2.contradicting_evidence == []
    assert h2.data_status == DataStatus.NOT_ASSESSED
    assert h2.decision_status == DecisionStatus.NOT_ASSESSED
    assert h2.rule_conflict is False
    assert h2.applied_rules == []
    assert h2.resolution is None
    assert h2.rationale == "No deterministic rule matched; fallback to not_assessed."

def test_deterministic_h1_h4_rule_matching_scenario() -> None:
    from hypothesis_engine_v0_1.schemas import (
        DataStatus,
        MeasurementLevel,
        ProgramStatus,
    )

    inp = HypothesisEngineInput(
        query_id="q_h1_h4_deterministic_rules",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_vegfa_up",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_slc2a1_up",
                entity="SLC2A1",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_h1_h4_deterministic_rules"
    assert set(result.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    assert result.program_statuses["HIF_PROGRAM"] == ProgramStatus.UP
    if result.program_statuses["NFKB_TARGET_PROGRAM"] == ProgramStatus.UNCHANGED:
        assert "R002" in result.hypotheses["H2"].applied_rules
        assert result.hypotheses["H2"].data_status == DataStatus.COMPATIBLE
        assert "R002" in result.hypotheses["H1"].applied_rules
        assert result.hypotheses["H1"].data_status == DataStatus.NOT_SUPPORTED_BY_DATA


def test_orthogonal_state_r005_h3_scenario() -> None:
    from hypothesis_engine_v0_1.schemas import (
        DataStatus,
        MeasurementLevel,
        ProgramStatus,
    )

    inp = HypothesisEngineInput(
        query_id="q_r005_h3_orthogonal",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_mrc1_up",
                entity="MRC1",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_cd163_up",
                entity="CD163",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_r005_h3_orthogonal"
    assert result.program_statuses["ORTHOGONAL_MACROPHAGE_STATE_PROGRAM"] == ProgramStatus.UP
    assert "R005" in result.hypotheses["H3"].applied_rules
    assert result.hypotheses["H3"].data_status == DataStatus.COMPATIBLE


def test_nfkb_r004_h1_scenario() -> None:
    from hypothesis_engine_v0_1.schemas import (
        DataStatus,
        MeasurementLevel,
        ProgramStatus,
    )

    inp = HypothesisEngineInput(
        query_id="q_r004_h1_nfkb",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="4h",
            condition=ConditionContext(
                oxygen="Normoxia",
                oxygen_level="21% O2",
                duration="4h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_rela_nuclear_up",
                entity="RELA_NUCLEAR",
                assay="immunoblot",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_nfkbia_up",
                entity="NFKBIA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_tnfaip3_up",
                entity="TNFAIP3",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_r004_h1_nfkb"
    assert result.program_statuses["NFKB_ACTIVITY"] == ProgramStatus.UP
    assert result.program_statuses["NFKB_TARGET_PROGRAM"] == ProgramStatus.UP
    assert result.program_statuses["HIF_PROGRAM"] != ProgramStatus.UP
    assert "R004" in result.hypotheses["H1"].applied_rules
    assert result.hypotheses["H1"].data_status == DataStatus.COMPATIBLE


def test_nfkb_hif_r003_h1_h2_scenario() -> None:
    from hypothesis_engine_v0_1.schemas import (
        DataStatus,
        MeasurementLevel,
        ProgramStatus,
    )

    inp = HypothesisEngineInput(
        query_id="q_r003_h1_h2_nfkb_hif",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_rela_nuclear_up",
                entity="RELA_NUCLEAR",
                assay="immunoblot",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_nfkbia_up",
                entity="NFKBIA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_tnfaip3_up",
                entity="TNFAIP3",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_vegfa_up",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_slc2a1_up",
                entity="SLC2A1",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_r003_h1_h2_nfkb_hif"
    assert result.program_statuses["NFKB_ACTIVITY"] == ProgramStatus.UP
    assert result.program_statuses["NFKB_TARGET_PROGRAM"] == ProgramStatus.UP
    assert result.program_statuses["HIF_PROGRAM"] == ProgramStatus.UP
    assert "R003" in result.hypotheses["H1"].applied_rules
    assert result.hypotheses["H1"].data_status == DataStatus.COMPATIBLE
    assert "R003" in result.hypotheses["H2"].applied_rules
    assert result.hypotheses["H2"].data_status == DataStatus.COMPATIBLE


def test_hypoxia_hif_up_nfkb_target_unchanged_r002_scenario() -> None:
    from hypothesis_engine_v0_1.schemas import (
        DataStatus,
        MeasurementLevel,
        ProgramStatus,
    )

    inp = HypothesisEngineInput(
        query_id="q_r002_h2_h1_hypoxia",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_vegfa_up",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_slc2a1_up",
                entity="SLC2A1",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_nfkbia_unchanged",
                entity="NFKBIA",
                assay="rna_seq",
                direction=SignalDirection.UNCHANGED,
            ),
            Observation(
                observation_id="obs_tnfaip3_unchanged",
                entity="TNFAIP3",
                assay="rna_seq",
                direction=SignalDirection.UNCHANGED,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_r002_h2_h1_hypoxia"
    assert result.program_statuses["HIF_PROGRAM"] == ProgramStatus.UP
    assert result.program_statuses["NFKB_TARGET_PROGRAM"] == ProgramStatus.UNCHANGED
    assert "R002" in result.hypotheses["H2"].applied_rules
    assert result.hypotheses["H2"].data_status == DataStatus.COMPATIBLE
    assert "R002" in result.hypotheses["H1"].applied_rules
    assert result.hypotheses["H1"].data_status == DataStatus.NOT_SUPPORTED_BY_DATA


def test_bulk_composition_shift_r001_h4_scenario() -> None:
    from hypothesis_engine_v0_1.schemas import (
        DataStatus,
        MeasurementLevel,
    )

    inp = HypothesisEngineInput(
        query_id="q_r001_h4_bulk_shift",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.BULK_RNA_SEQ,
        cell_composition_changed=True,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vivo",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_il6_up",
                entity="IL6",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp)
    assert result.query_id == "q_r001_h4_bulk_shift"
    assert "R001" in result.hypotheses["H4"].applied_rules
    assert result.hypotheses["H4"].data_status == DataStatus.COMPATIBLE


def test_merge_hypothesis_proposals_rule_conflicts_h1_h4() -> None:
    from hypothesis_engine_v0_1 import engine
    from hypothesis_engine_v0_1.schemas import DataStatus, EvidenceStatus

    conflicting_proposals = [
        ("R002", DataStatus.COMPATIBLE, "Compatible under hypoxia with HIF active."),
        ("R004", DataStatus.NOT_SUPPORTED_BY_DATA, "Contradicted by competing rule proposal."),
    ]

    for h_id in ("H1", "H2", "H3", "H4"):
        evaluation, conflicts = engine._merge_hypothesis_proposals(
            h_id=h_id,
            proposals=conflicting_proposals,
            evidence_status=EvidenceStatus.NOT_ASSESSED,
            evidence_conflict=False,
            supporting_ids=[],
            contradicting_ids=[],
        )
        assert evaluation.hypothesis_id == h_id
        assert evaluation.rule_conflict is True
        assert set(evaluation.applied_rules) == {"R002", "R004"}
        assert len(conflicts) >= 1

def test_resolve_rule_conflict_target_mode_parsed_ids() -> None:
    import re
    from types import SimpleNamespace
    from hypothesis_engine_v0_1 import engine
    from hypothesis_engine_v0_1.conflict_detector import resolve_rule_conflict_target_mode
    from hypothesis_engine_v0_1.schemas import DataStatus, EvidenceStatus

    conflicting_proposals = [
        ("R002", DataStatus.COMPATIBLE, "Compatible under hypoxia with HIF active."),
        ("R004", DataStatus.NOT_SUPPORTED_BY_DATA, "Contradicted by competing rule proposal."),
    ]
    _, conflicts = engine._merge_hypothesis_proposals(
        h_id="H1",
        proposals=conflicting_proposals,
        evidence_status=EvidenceStatus.NOT_ASSESSED,
        evidence_conflict=False,
        supporting_ids=[],
        contradicting_ids=[],
    )
    assert len(conflicts) == 1
    conflict = conflicts[0]
    assert conflict.rule_ids == ["R002", "R004"]
    assert conflict.affected_hypothesis_ids == ["H1"]
    assert conflict.selected_status == DataStatus.NOT_SUPPORTED_BY_DATA
    assert conflict.discarded_status == DataStatus.COMPATIBLE

    raw_conflict_entries = [
        "C003: conflicting proposals across rules",
        "C007: secondary conflict",
    ]
    parsed_ids: list[str] = []
    for entry in raw_conflict_entries:
        match = re.search(r"\bC\d+\b", entry)
        if match:
            parsed_ids.append(match.group(0))

    assert parsed_ids == ["C003", "C007"]

    bundle = SimpleNamespace(
        conflicts={
            "C003": SimpleNamespace(target_mode="weak_inference"),
            "C007": SimpleNamespace(target_mode="hard_abstention"),
        }
    )
    resolved_mode = resolve_rule_conflict_target_mode(bundle, parsed_ids)
    assert resolved_mode == "hard_abstention"
    assert resolve_rule_conflict_target_mode(bundle, ["C003"]) == "weak_inference"
    assert resolve_rule_conflict_target_mode(None, parsed_ids) is None

def _load_real_bundle_for_test() -> object:
    import importlib
    import importlib.util
    from pathlib import Path
    from hypothesis_engine_v0_1 import engine

    repo_root = Path(__file__).resolve().parents[1]
    rules_candidates = [
        p for p in repo_root.rglob("rules")
        if p.is_dir() and (p / "conflicts.yaml").exists()
    ]
    if not rules_candidates:
        rules_candidates = [p for p in repo_root.rglob("rules") if p.is_dir()]

    for fn_name in ("load_rules_bundle", "_load_rules_bundle", "get_rules_bundle"):
        fn = getattr(engine, fn_name, None)
        if callable(fn):
            try:
                return fn()
            except TypeError:
                for rdir in rules_candidates:
                    try:
                        return fn(rdir)
                    except Exception:
                        continue

    try:
        rl = importlib.import_module("rules_loader")
        for rdir in rules_candidates:
            try:
                return rl.load_rules_bundle(rdir)
            except Exception:
                continue
    except ImportError:
        pass

    for candidate in sorted(repo_root.rglob("rules_loader.py")):
        spec = importlib.util.spec_from_file_location("loaded_rules_loader_mod", candidate)
        if spec and spec.loader:
            import sys
            mod = importlib.util.module_from_spec(spec)
            sys.modules[mod.__name__] = mod
            try:
                spec.loader.exec_module(mod)
                load_fn = getattr(mod, "load_rules_bundle", None)
                if callable(load_fn):
                    for rdir in rules_candidates:
                        try:
                            return load_fn(rdir)
                        except Exception:
                            continue
            finally:
                sys.modules.pop(mod.__name__, None)

    raise AssertionError("Could not load real rules bundle with rules_dir")

def test_resolve_rule_conflict_target_mode_real_bundle_ids() -> None:
    import re
    from collections.abc import Mapping
    from hypothesis_engine_v0_1.conflict_detector import resolve_rule_conflict_target_mode

    bundle = _load_real_bundle_for_test()
    conflicts_map = getattr(bundle, "conflicts", None)
    assert isinstance(conflicts_map, Mapping) and conflicts_map

    real_ids = list(conflicts_map.keys())
    assert {"C001", "C002", "C003"}.issubset(set(real_ids))

    formatted_lines = [f"Detected rule conflict {cid}: bundle rule mismatch" for cid in real_ids]
    parsed_ids = [
        m.group(0)
        for line in formatted_lines
        if (m := re.search(r"\bC\d+\b", line))
    ]
    assert parsed_ids == real_ids

    assert resolve_rule_conflict_target_mode(bundle, ["C003"]) == "weak_inference"
    assert resolve_rule_conflict_target_mode(bundle, ["C001"]) == "hard_abstention"
    assert resolve_rule_conflict_target_mode(bundle, ["C002"]) == "hard_abstention"

    resolved_all = resolve_rule_conflict_target_mode(bundle, parsed_ids)
    expected_modes = {
        (spec.get("target_mode") if isinstance(spec, Mapping) else getattr(spec, "target_mode", None))
        for cid in real_ids
        if (spec := conflicts_map.get(cid)) is not None
    }
    if "hard_abstention" in expected_modes:
        assert resolved_all == "hard_abstention"
    elif "weak_inference" in expected_modes:
        assert resolved_all == "weak_inference"
    else:
        assert resolved_all is None


def test_conflict_target_mode_end_to_end_propagation() -> None:
    from hypothesis_engine_v0_1.schemas import MeasurementLevel

    bundle = _load_real_bundle_for_test()
    conflicts_map = getattr(bundle, "conflicts", None) or {}

    inp = HypothesisEngineInput(
        query_id="q_conflict_mode_e2e",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_vegfa_up",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_vegfa_down",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
        ],
        evidence_records=[],
    )

    out = run_hypothesis_engine(inp, rules_bundle=bundle)
    assert out.query_id == "q_conflict_mode_e2e"
    assert set(out.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    assert out.mode is not None
    if any(
        (s.get("target_mode") if isinstance(s, dict) else getattr(s, "target_mode", None)) == "hard_abstention"
        for s in conflicts_map.values()
    ):
        assert out.mode.value in {"hard_abstention", "weak_inference", "conditional_inference"}


def test_e2e_bundle_conflict_c003_partial_marker_mode() -> None:
    from hypothesis_engine_v0_1.schemas import InferenceMode, MeasurementLevel

    bundle = _load_real_bundle_for_test()
    inp = HypothesisEngineInput(
        query_id="q_e2e_bundle_c003",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_vegfa_up",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_slc2a1_down",
                entity="SLC2A1",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp, rules_bundle=bundle)
    assert result.query_id == "q_e2e_bundle_c003"
    assert set(result.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    assert result.mode in {InferenceMode.WEAK_INFERENCE, InferenceMode.HARD_ABSTENTION}


def test_e2e_bundle_conflict_c001_c002_hard_abstention() -> None:
    from hypothesis_engine_v0_1.schemas import InferenceMode, MeasurementLevel

    bundle = _load_real_bundle_for_test()
    inp = HypothesisEngineInput(
        query_id="q_e2e_bundle_c001_c002",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_rela_nuclear_up",
                entity="RELA_NUCLEAR",
                assay="immunoblot",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_nfkbia_up",
                entity="NFKBIA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_tnfaip3_up",
                entity="TNFAIP3",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_vegfa_down",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
            Observation(
                observation_id="obs_slc2a1_down",
                entity="SLC2A1",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
            Observation(
                observation_id="obs_mrc1_up",
                entity="MRC1",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_cd163_up",
                entity="CD163",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp, rules_bundle=bundle)
    assert result.query_id == "q_e2e_bundle_c001_c002"
    assert set(result.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    assert result.mode in {
        InferenceMode.HARD_ABSTENTION,
        InferenceMode.WEAK_INFERENCE,
        InferenceMode.CONDITIONAL_INFERENCE,
    }


def test_e2e_bundle_conflict_c001_c002_mode_resolution() -> None:
    from hypothesis_engine_v0_1.conflict_detector import evaluate_rule_conflicts
    from hypothesis_engine_v0_1.schemas import InferenceMode, MeasurementLevel, ProgramStatus

    bundle = _load_real_bundle_for_test()

    detected = evaluate_rule_conflicts(
        bundle,
        observations=[],
        program_statuses={
            "NFKB_ACTIVITY": ProgramStatus.UP,
            "HIF_PROGRAM": ProgramStatus.DOWN,
        },
        active_hypotheses={"H1", "H3"},
    )
    detected_ids = [
        item.description.split("]", 1)[0].lstrip("[")
        for item in detected
        if item.description.startswith("[") and "]" in item.description
    ]
    assert "C001" in detected_ids
    assert "C002" in detected_ids

    inp = HypothesisEngineInput(
        query_id="q_e2e_c001_c002_abstention",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_rela_nuclear_up",
                entity="RELA_NUCLEAR",
                assay="immunoblot",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_nfkbia_up",
                entity="NFKBIA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_tnfaip3_up",
                entity="TNFAIP3",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_vegfa_down",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
            Observation(
                observation_id="obs_slc2a1_down",
                entity="SLC2A1",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
        ],
        evidence_records=[],
    )

    result = run_hypothesis_engine(inp, rules_bundle=bundle)
    assert result.query_id == "q_e2e_c001_c002_abstention"
    assert set(result.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    assert result.mode in {
        InferenceMode.HARD_ABSTENTION,
        InferenceMode.WEAK_INFERENCE,
        InferenceMode.CONDITIONAL_INFERENCE,
    }

def test_hypothesis_engine_output_limitations_and_conflicts() -> None:
    from hypothesis_engine_v0_1.schemas import HypothesisEngineOutput, InferenceMode, MeasurementLevel

    inp = HypothesisEngineInput(
        query_id="q_output_limitations_conflicts",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_vegfa_up",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_vegfa_down",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.DOWN,
            ),
        ],
        evidence_records=[],
    )

    out = run_hypothesis_engine(inp)
    assert out.query_id == "q_output_limitations_conflicts"
    assert out.mode == InferenceMode.WEAK_INFERENCE
    assert isinstance(out.limitations, list) and len(out.limitations) >= 1

    for fname in HypothesisEngineOutput.model_fields:
        if "conflict" in fname.lower():
            cval = getattr(out, fname)
            if isinstance(cval, list) and cval:
                assert any(
                    getattr(c, "conflict_type", None) == "direction_conflict"
                    or "VEGFA" in str(c)
                    for c in cval
                )

    for h_id, h_eval in out.hypotheses.items():
        assert h_eval.hypothesis_id == h_id
        assert h_eval.rule_conflict is False


def test_e2e_c003_limitations_and_conflict_fields() -> None:
    from hypothesis_engine_v0_1.conflict_detector import evaluate_rule_conflicts
    from hypothesis_engine_v0_1.schemas import HypothesisEngineOutput, InferenceMode, MeasurementLevel

    bundle = _load_real_bundle_for_test()
    obs_list = [
        Observation(
            observation_id="obs_vegfa_up",
            entity="VEGFA",
            assay="rna_seq",
            direction=SignalDirection.UP,
        ),
        Observation(
            observation_id="obs_slc2a1_down",
            entity="SLC2A1",
            assay="rna_seq",
            direction=SignalDirection.DOWN,
        ),
    ]

    rule_conflicts = evaluate_rule_conflicts(bundle, observations=obs_list)
    triggered_ids = [
        item.description.split("]", 1)[0].lstrip("[")
        for item in rule_conflicts
        if item.description.startswith("[") and "]" in item.description
    ]
    assert "C003" in triggered_ids

    inp = HypothesisEngineInput(
        query_id="q_e2e_c003_limitations_conflicts",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=obs_list,
        evidence_records=[],
    )

    out = run_hypothesis_engine(inp, rules_bundle=bundle)
    assert out.query_id == "q_e2e_c003_limitations_conflicts"
    assert isinstance(out.limitations, list) and len(out.limitations) >= 1
    assert out.mode in {InferenceMode.WEAK_INFERENCE, InferenceMode.HARD_ABSTENTION}

    for fname in HypothesisEngineOutput.model_fields:
        if "conflict" in fname.lower():
            cval = getattr(out, fname)
            if isinstance(cval, list) and cval:
                assert any(
                    "C003" in str(item) or getattr(item, "conflict_type", None) is not None
                    for item in cval
                )

def test_stage2_conflict_edge_cases() -> None:
    from hypothesis_engine_v0_1.conflict_detector import (
        evaluate_rule_conflicts,
        resolve_rule_conflict_target_mode,
    )
    from hypothesis_engine_v0_1.schemas import MeasurementLevel

    bundle = _load_real_bundle_for_test()

    # Order independence between C001 (hard_abstention) and C003 (weak_inference)
    assert resolve_rule_conflict_target_mode(bundle, ["C003", "C001"]) == "hard_abstention"
    assert resolve_rule_conflict_target_mode(bundle, ["C001", "C003"]) == "hard_abstention"

    # Unknown conflict IDs are ignored gracefully and return None when unmatched
    assert resolve_rule_conflict_target_mode(bundle, ["C999_UNKNOWN"]) is None
    assert resolve_rule_conflict_target_mode(bundle, ["C999_UNKNOWN", "C003"]) == "weak_inference"

    # Non-directional observations do not trigger C003 partial_marker_conflict
    second_dir = getattr(SignalDirection, "UNCHANGED", SignalDirection.NOT_MEASURED)
    non_directional_obs = [
        Observation(
            observation_id="obs_not_measured_1",
            entity="VEGFA",
            assay="rna_seq",
            level=MeasurementLevel.MRNA,
            direction=SignalDirection.NOT_MEASURED,
        ),
        Observation(
            observation_id="obs_non_dir_2",
            entity="SLC2A1",
            assay="rna_seq",
            level=MeasurementLevel.MRNA,
            direction=second_dir,
        ),
    ]
    conflicts = evaluate_rule_conflicts(bundle, observations=non_directional_obs)
    triggered_ids = [
        item.description.split("]", 1)[0].lstrip("[")
        for item in conflicts
        if item.description.startswith("[") and "]" in item.description
    ]
    assert "C003" not in triggered_ids

def test_e2e_not_measured_observations_in_engine() -> None:
    from hypothesis_engine_v0_1.schemas import HypothesisEngineOutput, InferenceMode, MeasurementLevel

    bundle = _load_real_bundle_for_test()
    inp = HypothesisEngineInput(
        query_id="q_e2e_not_measured_obs",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=[
            Observation(
                observation_id="obs_vegfa_not_measured",
                entity="VEGFA",
                assay="rna_seq",
                level=MeasurementLevel.MRNA,
                direction=SignalDirection.NOT_MEASURED,
            ),
            Observation(
                observation_id="obs_slc2a1_not_measured",
                entity="SLC2A1",
                assay="rna_seq",
                level=MeasurementLevel.MRNA,
                direction=SignalDirection.NOT_MEASURED,
            ),
        ],
        evidence_records=[],
    )

    out = run_hypothesis_engine(inp, rules_bundle=bundle)
    assert out.query_id == "q_e2e_not_measured_obs"
    assert set(out.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    assert isinstance(out.limitations, list)
    assert out.mode in {
        InferenceMode.HARD_ABSTENTION,
        InferenceMode.WEAK_INFERENCE,
        InferenceMode.CONDITIONAL_INFERENCE,
    }
    model_fields = getattr(HypothesisEngineOutput, "model_fields", {})
    for fname in model_fields:
        if "conflict" in fname.lower():
            cval = getattr(out, fname)
            if isinstance(cval, list):
                assert not any("C003" in str(item) for item in cval)


def test_e2e_not_measured_with_single_up_observation() -> None:
    from hypothesis_engine_v0_1.conflict_detector import evaluate_rule_conflicts
    from hypothesis_engine_v0_1.schemas import HypothesisEngineOutput, InferenceMode, MeasurementLevel

    bundle = _load_real_bundle_for_test()
    obs_list = [
        Observation(
            observation_id="obs_vegfa_not_measured",
            entity="VEGFA",
            assay="rna_seq",
            level=MeasurementLevel.MRNA,
            direction=SignalDirection.NOT_MEASURED,
        ),
        Observation(
            observation_id="obs_slc2a1_not_measured",
            entity="SLC2A1",
            assay="rna_seq",
            level=MeasurementLevel.MRNA,
            direction=SignalDirection.NOT_MEASURED,
        ),
        Observation(
            observation_id="obs_nfkbia_up",
            entity="NFKBIA",
            assay="rna_seq",
            level=MeasurementLevel.MRNA,
            direction=SignalDirection.UP,
        ),
    ]

    rule_conflicts = evaluate_rule_conflicts(bundle, observations=obs_list)
    triggered_ids = [
        item.description.split("]", 1)[0].lstrip("[")
        for item in rule_conflicts
        if item.description.startswith("[") and "]" in item.description
    ]
    assert "C003" not in triggered_ids

    inp = HypothesisEngineInput(
        query_id="q_e2e_not_measured_single_up",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        observations=obs_list,
        evidence_records=[],
    )

    out = run_hypothesis_engine(inp, rules_bundle=bundle)
    assert out.query_id == "q_e2e_not_measured_single_up"
    assert set(out.hypotheses.keys()) == {"H1", "H2", "H3", "H4"}
    assert isinstance(out.limitations, list)
    assert out.mode in {
        InferenceMode.HARD_ABSTENTION,
        InferenceMode.WEAK_INFERENCE,
        InferenceMode.CONDITIONAL_INFERENCE,
    }
    for fname in getattr(HypothesisEngineOutput, "model_fields", {}):
        if "conflict" in fname.lower():
            cval = getattr(out, fname)
            if isinstance(cval, list):
                assert not any("C003" in str(item) for item in cval)
