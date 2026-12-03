from __future__ import annotations

from hypothesis_engine_v0_1.context_matching_layer import ContextMatchingLayer
from hypothesis_engine_v0_1.evidence_layer import (
    EvidenceLayer,
    EvidenceRecord,
    EvidenceStrength,
    EvidenceType,
)
from hypothesis_engine_v0_1.perturbation_layer import (
    ExpectedEffectDirection,
    PerturbationEvaluation,
    PerturbationLayer,
    PerturbationSpec,
    PerturbationType,
)
from hypothesis_engine_v0_1.provenance_layer import ProvenanceLayer
from hypothesis_engine_v0_1.stage6_coordinator import (
    Stage6Coordinator,
    Stage6PipelineResult,
    Stage6TargetReport,
)
from hypothesis_engine_v0_1.uncertainty_layer import UncertaintyAssessment, UncertaintyLayer


def test_coordinator_end_to_end_single_target() -> None:
    rec = EvidenceRecord(
        evidence_id="ev_il1b_1",
        source_type="rna_seq",
        source_id="src_geo_101",
        context={"cell_type": "macrophage", "tissue": "lung", "target": "IL1B"},
        evidence_type=EvidenceType.TRANSCRIPTOMIC,
        evidence_strength=EvidenceStrength.MODERATE,
    )
    pert = PerturbationSpec(
        perturbation_id="pert_il1b_ko",
        target_entity="IL1B",
        perturbation_type=PerturbationType.KNOCKOUT,
        expected_direction=ExpectedEffectDirection.DECREASE,
        context={"cell_type": "macrophage", "tissue": "lung"},
    )

    coordinator = Stage6Coordinator(
        context_layer=ContextMatchingLayer(),
        evidence_layer=EvidenceLayer(),
        provenance_layer=ProvenanceLayer(),
        perturbation_layer=PerturbationLayer(),
        uncertainty_layer=UncertaintyLayer(),
    )

    result = coordinator.run(
        run_id="run_stage6_001",
        targets=["IL1B"],
        evidence_records=[rec],
        target_contexts={"IL1B": {"cell_type": "macrophage", "tissue": "lung"}},
        perturbations_by_target={"IL1B": [pert]},
        hypothesis_ids_by_target={"IL1B": "hyp_il1b_m1"},
    )

    assert isinstance(result, Stage6PipelineResult)
    assert result.run_id == "run_stage6_001"
    assert "IL1B" in result.target_reports

    report: Stage6TargetReport = result.target_reports["IL1B"]
    assert report.hypothesis_id == "hyp_il1b_m1"
    assert len(report.provenance_ids) >= 4
    assert len(set(report.provenance_ids)) == len(report.provenance_ids)
    assert isinstance(report.uncertainty_assessment, UncertaintyAssessment)
    assert len(report.perturbation_evaluations) == 1
    assert isinstance(report.perturbation_evaluations[0], PerturbationEvaluation)


def test_coordinator_handles_missing_context_and_empty_evidence() -> None:
    coordinator = Stage6Coordinator()
    result = coordinator.run(
        run_id="run_stage6_empty",
        targets=["TNF"],
        evidence_records=[],
    )

    assert result.total_candidate_evidence == 0
    assert result.total_accepted_evidence == 0
    report = result.target_reports["TNF"]
    assert report.accepted_evidence == []
    assert isinstance(report.uncertainty_assessment, UncertaintyAssessment)
    assert len(set(report.provenance_ids)) == len(report.provenance_ids)
