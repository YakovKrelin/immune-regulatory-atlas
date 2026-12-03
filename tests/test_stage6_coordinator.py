from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from hypothesis_engine_v0_1.context_matching_layer import (
    ContextMatchResult,
    ContextMatchingLayer,
    ContextMatchStatus,
)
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


@dataclass
class _StubContextLayer:
    def evaluate_context(self, record: EvidenceRecord, target_context: dict[str, Any]) -> bool:
        return bool(target_context.get("allow", True))


@dataclass
class _StubEvidenceLayer:
    records: list[EvidenceRecord] = field(default_factory=list)


@dataclass
class _StubProvenanceLayer:
    records: list[Any] = field(default_factory=list)


@dataclass
class _StubPerturbationLayer:
    registered: list[PerturbationSpec] = field(default_factory=list)
    evaluations: list[PerturbationEvaluation] = field(default_factory=list)

    def register_perturbation(self, spec: PerturbationSpec) -> None:
        self.registered.append(spec)

    def evaluate(self, pert_id: str, hypothesis_id: str) -> str:
        return f"non_evaluation_result:{pert_id}:{hypothesis_id}"


@dataclass
class _StubUncertaintyLayer:
    assessments: dict[str, UncertaintyAssessment] = field(default_factory=dict)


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


def test_coordinator_rejects_mismatched_context_and_records_discordant_perturbation() -> None:
    rec = EvidenceRecord(
        evidence_id="ev_ccl2_1",
        source_type="proteomics",
        source_id="src_pxd_202",
        context={"cell_type": "microglia", "tissue": "brain"},
        evidence_type=EvidenceType.PROTEOMIC,
        evidence_strength=EvidenceStrength.STRONG,
    )
    pert = PerturbationSpec(
        perturbation_id="pert_ccl2_ko",
        target_entity="CCL2",
        perturbation_type=PerturbationType.KNOCKOUT,
        expected_direction=ExpectedEffectDirection.DECREASE,
        context={"cell_type": "macrophage", "tissue": "lung"},
    )

    pert_layer = PerturbationLayer()
    pert_layer.register_perturbation(pert)
    pert_layer.evaluations.append(
        PerturbationEvaluation(
            perturbation_id="pert_ccl2_ko",
            hypothesis_id="hyp_ccl2",
            observed_direction=ExpectedEffectDirection.INCREASE,
            matches_expectation=False,
            is_conclusive=False,
            notes="Opposite direction in baseline evaluation.",
        )
    )

    coordinator = Stage6Coordinator(perturbation_layer=pert_layer)
    result = coordinator.run(
        run_id="run_stage6_discordant",
        targets=["CCL2"],
        evidence_records=[rec],
        target_contexts={"CCL2": {"cell_type": "macrophage", "tissue": "lung"}},
        perturbations_by_target={"CCL2": [pert]},
        hypothesis_ids_by_target={"CCL2": "hyp_ccl2"},
    )

    report = result.target_reports["CCL2"]
    assert "ev_ccl2_1" in report.rejected_evidence_ids
    assert report.accepted_evidence == []
    assert report.uncertainty_assessment is not None
    assert report.uncertainty_assessment.blocks_strong_claim is True
    assert any(m.status == ContextMatchStatus.MISMATCH for m in report.context_matches)


def test_coordinator_fallback_branches_with_stub_layers() -> None:
    rec_keep = EvidenceRecord(
        evidence_id="ev_stub_keep",
        source_type="rna_seq",
        source_id="src_stub_1",
        context={"cell_type": "macrophage"},
    )
    rec_drop = EvidenceRecord(
        evidence_id="ev_stub_drop",
        source_type="rna_seq",
        source_id="src_stub_2",
        context={"cell_type": "t_cell"},
    )
    pert = PerturbationSpec(
        perturbation_id="pert_stub_1",
        target_entity="STAT1",
        perturbation_type=PerturbationType.KNOCKDOWN,
        expected_direction=ExpectedEffectDirection.DECREASE,
    )

    prov_stub = _StubProvenanceLayer()
    ev_stub = _StubEvidenceLayer()
    pert_stub = _StubPerturbationLayer()
    unc_stub = _StubUncertaintyLayer()

    coordinator = Stage6Coordinator(
        context_layer=_StubContextLayer(),  # type: ignore[arg-type]
        evidence_layer=ev_stub,  # type: ignore[arg-type]
        provenance_layer=prov_stub,  # type: ignore[arg-type]
        perturbation_layer=pert_stub,  # type: ignore[arg-type]
        uncertainty_layer=unc_stub,  # type: ignore[arg-type]
    )

    result_allow = coordinator.run(
        run_id="run_stub_allow",
        targets=["STAT1"],
        evidence_records=[rec_keep],
        target_contexts={"STAT1": {"allow": True}},
        perturbations_by_target={"STAT1": [pert]},
    )
    assert "STAT1" in result_allow.target_reports
    assert len(ev_stub.records) == 1
    assert len(prov_stub.records) >= 4
    assert len(pert_stub.evaluations) == 1
    assert "STAT1" in unc_stub.assessments

    result_deny = coordinator.run(
        run_id="run_stub_deny",
        targets=["STAT1"],
        evidence_records=[rec_drop],
        target_contexts={"STAT1": {"allow": False}},
    )
    assert "ev_stub_drop" in result_deny.target_reports["STAT1"].rejected_evidence_ids
