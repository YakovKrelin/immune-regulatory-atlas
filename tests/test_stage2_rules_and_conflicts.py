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

    conflicts = evaluate_rule_conflicts(inp)
    assert isinstance(conflicts, list)

    target_mode = resolve_rule_conflict_target_mode(bundle, conflicts)
    assert target_mode is None or isinstance(target_mode, InferenceMode)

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
