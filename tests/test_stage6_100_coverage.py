from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any
import pytest

from hypothesis_engine_v0_1 import stage6_coordinator as coord_mod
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
from hypothesis_engine_v0_1.provenance_layer import (
    ProvenanceEntityKind,
    ProvenanceLayer,
    ProvenanceRecord,
)
from hypothesis_engine_v0_1.stage6_coordinator import (
    Stage6Coordinator,
    _pick_enum_member,
)
from hypothesis_engine_v0_1.uncertainty_layer import (
    UncertaintyAssessment,
    UncertaintyCategory,
    UncertaintyFactor,
    UncertaintyLayer,
    UncertaintyLevel,
)


def test_pick_enum_member_empty_and_fallback_branches() -> None:
    class _EmptyEnum:
        __members__: dict[str, Any] = {}

    class _CustomEnum:
        __members__ = {"CUSTOM_ONLY": "custom_val"}

    assert _pick_enum_member(_EmptyEnum, ["HIGH", "LOW"]) is None
    assert _pick_enum_member(_CustomEnum, ["HIGH", "LOW"]) == "custom_val"


def test_context_matching_layer_validation_and_insufficient_context() -> None:
    layer = ContextMatchingLayer()

    with pytest.raises(ValueError, match="min_score must be between 0.0 and 1.0"):
        layer.filter_compatible(
            {"cell_type": "macrophage"},
            [("cand_1", {"cell_type": "macrophage"})],
            min_score=1.5,
        )

    neg_layer = ContextMatchingLayer(weights={"cell_type": -0.5})
    with pytest.raises(ValueError, match="Negative context weight"):
        neg_layer.match({"cell_type": "macrophage"}, {"cell_type": "macrophage"})

    res_insuff = layer.match({"cell_type": "macrophage"}, {})
    assert isinstance(res_insuff, ContextMatchResult)
    assert res_insuff.status == ContextMatchStatus.INSUFFICIENT_CONTEXT

    res_empty = layer.match({}, {"cell_type": "macrophage"})
    assert res_empty.status == ContextMatchStatus.EXACT_MATCH
    assert res_empty.match_score == 1.0

def test_evidence_layer_get_by_id_found_and_missing() -> None:
    ev_layer = EvidenceLayer()
    rec = EvidenceRecord(evidence_id="ev_find_me", source_type="assay", source_id="s1")
    ev_layer.add_record(rec)
    assert ev_layer.get_by_id("ev_find_me") == rec
    assert ev_layer.get_by_id("ev_missing") is None


def test_perturbation_layer_validation_register_many_get_and_eval_errors() -> None:
    with pytest.raises(ValueError, match="perturbation_id must be non-empty"):
        PerturbationSpec(
            perturbation_id="   ",
            target_entity="IL1B",
            perturbation_type=PerturbationType.KNOCKOUT,
            expected_direction=ExpectedEffectDirection.DECREASE,
        )

    with pytest.raises(ValueError, match="target_entity must be non-empty"):
        PerturbationSpec(
            perturbation_id="p_bad_target",
            target_entity="  ",
            perturbation_type=PerturbationType.KNOCKOUT,
            expected_direction=ExpectedEffectDirection.DECREASE,
        )

    p1 = PerturbationSpec(
        perturbation_id="p1",
        target_entity="TNF",
        perturbation_type=PerturbationType.KNOCKOUT,
        expected_direction=ExpectedEffectDirection.DECREASE,
    )
    p2 = PerturbationSpec(
        perturbation_id="p2",
        target_entity="TNF",
        perturbation_type=PerturbationType.OVEREXPRESSION,
        expected_direction=ExpectedEffectDirection.INCREASE,
    )

    layer = PerturbationLayer()
    layer.register_many([p1, p2])
    assert layer.get_perturbation("p1") == p1
    assert layer.get_perturbation("p_unknown") is None

    with pytest.raises(ValueError, match="hypothesis_id must be non-empty"):
        layer.evaluate_hypothesis("p1", "   ", ExpectedEffectDirection.DECREASE)


def test_provenance_layer_validation_get_cycle_and_missing_parent() -> None:
    with pytest.raises(ValueError, match="provenance_id must be non-empty"):
        ProvenanceRecord(
            provenance_id="",
            entity_kind=ProvenanceEntityKind.OBSERVATION,
            entity_id="e1",
        )

    with pytest.raises(ValueError, match="entity_id must be non-empty"):
        ProvenanceRecord(
            provenance_id="pr_bad_ent",
            entity_kind=ProvenanceEntityKind.OBSERVATION,
            entity_id=" ",
        )

    layer = ProvenanceLayer()
    r1 = ProvenanceRecord(
        provenance_id="pr_1",
        entity_kind=ProvenanceEntityKind.OBSERVATION,
        entity_id="obs_1",
        parent_ids=("pr_2", "pr_nonexistent"),
    )
    r2 = ProvenanceRecord(
        provenance_id="pr_2",
        entity_kind=ProvenanceEntityKind.HYPOTHESIS,
        entity_id="hyp_1",
        parent_ids=("pr_1",),
    )
    layer.add_many([r1, r2])

    assert layer.get_by_id("pr_1") == r1
    assert layer.get_by_id("pr_missing") is None

    chain = layer.lineage_chain("pr_1")
    assert len(chain) == 2
    assert {item.provenance_id for item in chain} == {"pr_1", "pr_2"}


def test_uncertainty_layer_validation_errors() -> None:
    with pytest.raises(ValueError, match="factor_id must be non-empty"):
        UncertaintyFactor(
            factor_id=" ",
            category=UncertaintyCategory.MISSING_CONTEXT,
            level=UncertaintyLevel.LOW,
            description="desc",
        )

    with pytest.raises(ValueError, match="target_id must be non-empty"):
        UncertaintyAssessment(
            target_id="",
            overall_level=UncertaintyLevel.LOW,
            confidence_score=0.8,
            blocks_strong_claim=False,
        )

    with pytest.raises(ValueError, match="confidence_score must be between 0.0 and 1.0"):
        UncertaintyAssessment(
            target_id="IL6",
            overall_level=UncertaintyLevel.LOW,
            confidence_score=1.2,
            blocks_strong_claim=False,
        )

    ul = UncertaintyLayer()
    with pytest.raises(ValueError, match="target_id must be non-empty"):
        ul.assess_target("  ")


def test_coordinator_remaining_signature_and_fallback_branches(monkeypatch: pytest.MonkeyPatch) -> None:
    @dataclass
    class _SingleArgContextLayer:
        def evaluate(self, target_context: dict[str, Any]) -> bool:
            return bool(target_context.get("ok", True))

    @dataclass
    class _TypeErrorThenTwoArgContextLayer:
        def match(self, a: Any, b: Any | None = None) -> ContextMatchResult:
            if b is None:
                raise TypeError("force fallback to (target_context, cand_dict)")
            return ContextMatchResult(
                target_context=dict(a) if isinstance(a, dict) else {},
                candidate_context=dict(b) if isinstance(b, dict) else {},
                match_score=0.9,
                status=ContextMatchStatus.EXACT_MATCH,
                matched_keys=("cell_type",),
                mismatched_keys=(),
                missing_keys=(),
            )

    @dataclass
    class _PlainRecordListLayer:
        records: list[Any] = field(default_factory=list)

    @dataclass
    class _PertSpecArgEvaluator:
        perturbations: dict[str, PerturbationSpec] = field(default_factory=dict)
        evaluations: list[PerturbationEvaluation] = field(default_factory=list)

        def evaluate(self, spec_or_id: Any, hypothesis_id: str | None = None) -> PerturbationEvaluation:
            if isinstance(spec_or_id, str):
                raise TypeError("force spec signature")
            if hypothesis_id is None:
                raise TypeError("force single-arg signature")
            ev = PerturbationEvaluation(
                perturbation_id=spec_or_id.perturbation_id,
                hypothesis_id=hypothesis_id,
                observed_direction=ExpectedEffectDirection.DECREASE,
                matches_expectation=False,
                is_conclusive=False,
                notes="discordant via spec signature",
            )
            self.evaluations.append(ev)
            return ev

    @dataclass
    class _PertSingleArgEvaluator:
        registered: list[PerturbationSpec] = field(default_factory=list)
        evaluations: list[PerturbationEvaluation] = field(default_factory=list)

        def register_perturbation(self, spec: PerturbationSpec) -> None:
            self.registered.append(spec)

        def evaluate(self, pert_id: str) -> PerturbationEvaluation:
            return PerturbationEvaluation(
                perturbation_id=pert_id,
                hypothesis_id="hyp_single",
                observed_direction=ExpectedEffectDirection.DECREASE,
                matches_expectation=True,
                is_conclusive=True,
            )

    @dataclass
    class _UncertaintyKwargsThenSingleArg:
        assessments: dict[str, UncertaintyAssessment] = field(default_factory=dict)

        def assess(
            self,
            target_id: str | None = None,
            factors: tuple[UncertaintyFactor, ...] | None = None,
        ) -> UncertaintyAssessment:
            if target_id is None or factors is None:
                raise TypeError("force single-arg assess(target)")
            if len(factors) >= 2:
                raise TypeError("force kwargs assess(target_id=..., factors=...)")
            return UncertaintyAssessment(
                target_id=target_id,
                overall_level=UncertaintyLevel.MODERATE,
                confidence_score=0.75,
                blocks_strong_claim=False,
                factors=factors,
            )

    rec = EvidenceRecord(
        evidence_id="ev_rem_1",
        source_type="rna_seq",
        source_id="src_rem_1",
        context={"cell_type": "macrophage"},
        evidence_type=EvidenceType.TRANSCRIPTOMIC,
        evidence_strength=EvidenceStrength.MODERATE,
    )
    pert = PerturbationSpec(
        perturbation_id="pert_rem_1",
        target_entity="IRF5",
        perturbation_type=PerturbationType.KNOCKOUT,
        expected_direction=None,  # type: ignore[arg-type]
        context={"cell_type": "macrophage"},
    )

    c1 = Stage6Coordinator(
        context_layer=_SingleArgContextLayer(),  # type: ignore[arg-type]
        evidence_layer=_PlainRecordListLayer(),  # type: ignore[arg-type]
        provenance_layer=_PlainRecordListLayer(),  # type: ignore[arg-type]
        perturbation_layer=_PertSingleArgEvaluator(),  # type: ignore[arg-type]
        uncertainty_layer=_UncertaintyKwargsThenSingleArg(),  # type: ignore[arg-type]
    )
    res1 = c1.run(
        run_id="run_rem_1",
        targets=["IRF5"],
        evidence_records=[rec],
        target_contexts={"IRF5": {"cell_type": "macrophage", "ok": True}},
        perturbations_by_target={"IRF5": [pert]},
    )
    assert "IRF5" in res1.target_reports

    c2 = Stage6Coordinator(
        context_layer=_TypeErrorThenTwoArgContextLayer(),  # type: ignore[arg-type]
        perturbation_layer=_PertSpecArgEvaluator(),  # type: ignore[arg-type]
    )
    res2 = c2.run(
        run_id="run_rem_2",
        targets=["IRF5"],
        evidence_records=[rec],
        target_contexts={"IRF5": {"cell_type": "macrophage"}},
        perturbations_by_target={"IRF5": [pert]},
    )
    rep2 = res2.target_reports["IRF5"]
    assert rep2.uncertainty_assessment is not None
    assert rep2.uncertainty_assessment.blocks_strong_claim is True

    monkeypatch.setattr(coord_mod, "_pick_enum_member", lambda *args, **kwargs: None)
    c3 = Stage6Coordinator(
        perturbation_layer=object(),  # type: ignore[arg-type]
        uncertainty_layer=object(),  # type: ignore[arg-type]
    )
    res3 = c3.run(
        run_id="run_rem_3",
        targets=["IRF5"],
        evidence_records=[],
        target_contexts={"IRF5": {"cell_type": "macrophage"}},
        perturbations_by_target={"IRF5": [pert]},
    )
    assert res3.target_reports["IRF5"].uncertainty_assessment is not None


def test_context_match_result_invalid_score_and_coordinator_final_branches() -> None:
    with pytest.raises(ValueError, match="match_score must be between 0.0 and 1.0"):
        ContextMatchResult(
            target_context={"cell_type": "macrophage"},
            candidate_context={"cell_type": "macrophage"},
            status=ContextMatchStatus.EXACT_MATCH,
            match_score=1.25,
            matched_keys=("cell_type",),
            mismatched_keys=(),
            missing_keys=(),
        )

    @dataclass
    class _NoAddNoRecordsProvenance:
        note: str = "no add_record or records list"

    @dataclass
    class _NoAddNoRecordsEvidence:
        note: str = "no add_record or records list"

    @dataclass
    class _TypeErrorThenTwoArgMatchCallable:
        def match(self, a: Any, b: Any) -> ContextMatchResult:
            if not isinstance(a, dict) or not isinstance(b, dict):
                raise TypeError("force fallback to (target_context, cand_dict)")
            return ContextMatchResult(
                target_context=dict(a),
                candidate_context=dict(b),
                status=ContextMatchStatus.EXACT_MATCH,
                match_score=1.0,
                matched_keys=("cell_type",),
                mismatched_keys=(),
                missing_keys=(),
            )

    @dataclass
    class _NonBoolNonResultContextLayer:
        def match(self, target_context: dict[str, Any], candidate_context: dict[str, Any]) -> str:
            return "unrecognized_return_value"

    @dataclass
    class _PertEvalNoEvaluationsList:
        perturbations: dict[str, PerturbationSpec] = field(default_factory=dict)

        def evaluate(self, pert_id: str, hypothesis_id: str) -> PerturbationEvaluation:
            return PerturbationEvaluation(
                perturbation_id=pert_id,
                hypothesis_id=hypothesis_id,
                observed_direction=ExpectedEffectDirection.DECREASE,
                matches_expectation=True,
                is_conclusive=True,
            )

    @dataclass
    class _UncertaintyAssessTwoArgsThenKwargsThenSingle:
        def assess(
            self,
            target_id: str | None = None,
            factors: tuple[UncertaintyFactor, ...] | None = None,
        ) -> UncertaintyAssessment:
            if target_id is not None and factors is not None:
                if len(factors) == 1:
                    raise TypeError("force kwargs call on 1-factor case")
                raise TypeError("force single-arg call on >=2-factor case")
            if target_id is not None and factors is None:
                return UncertaintyAssessment(
                    target_id=target_id,
                    overall_level=UncertaintyLevel.HIGH,
                    confidence_score=0.4,
                    blocks_strong_claim=True,
                    factors=(),
                )
            raise AssertionError("Unexpected arguments to assess")

    rec = EvidenceRecord(
        evidence_id="ev_final_1",
        source_type="rna_seq",
        source_id="src_final_1",
        context={"cell_type": "macrophage"},
        evidence_type=EvidenceType.TRANSCRIPTOMIC,
        evidence_strength=EvidenceStrength.MODERATE,
    )
    pert = PerturbationSpec(
        perturbation_id="pert_final_1",
        target_entity="STAT1",
        perturbation_type=PerturbationType.KNOCKOUT,
        expected_direction=ExpectedEffectDirection.DECREASE,
        context={"cell_type": "macrophage"},
    )

    c_a = Stage6Coordinator(
        context_layer=_TypeErrorThenTwoArgMatchCallable(),  # type: ignore[arg-type]
        evidence_layer=_NoAddNoRecordsEvidence(),  # type: ignore[arg-type]
        provenance_layer=_NoAddNoRecordsProvenance(),  # type: ignore[arg-type]
        perturbation_layer=_PertEvalNoEvaluationsList(),  # type: ignore[arg-type]
        uncertainty_layer=_UncertaintyAssessTwoArgsThenKwargsThenSingle(),  # type: ignore[arg-type]
    )
    out_a = c_a.run(
        run_id="run_final_a",
        targets=["STAT1"],
        evidence_records=[rec],
        target_contexts={"STAT1": {"cell_type": "macrophage"}},
        perturbations_by_target={"STAT1": [pert]},
    )
    assert out_a.target_reports["STAT1"].uncertainty_assessment is not None

    c_b = Stage6Coordinator(
        context_layer=_NonBoolNonResultContextLayer(),  # type: ignore[arg-type]
        uncertainty_layer=_UncertaintyAssessTwoArgsThenKwargsThenSingle(),  # type: ignore[arg-type]
    )
    out_b = c_b.run(
        run_id="run_final_b",
        targets=["STAT1"],
        evidence_records=[],
        target_contexts={},
        perturbations_by_target={"STAT1": [pert]},
    )
    assert out_b.target_reports["STAT1"].uncertainty_assessment is not None


def test_coordinator_exact_100_percent_branches() -> None:
    @dataclass
    class _MatchRaisesTypeErrorFallback:
        def match(self, a: Any, b: Any) -> bool:
            if not isinstance(b, dict):
                raise TypeError("trigger except TypeError fallback")
            return False

    @dataclass
    class _EvaluateNonBoolFallback:
        def evaluate(self, target_context: dict[str, Any]) -> str:
            return "not_a_bool_or_match_result"

    @dataclass
    class _AssessReturnsNonAssessment:
        def assess(self, target_id: str, factors: tuple[UncertaintyFactor, ...]) -> str:
            return "not_an_assessment"

    rec = EvidenceRecord(
        evidence_id="ev_100_1",
        source_type="rna_seq",
        source_id="src_100_1",
        context={"cell_type": "macrophage"},
        evidence_type=EvidenceType.TRANSCRIPTOMIC,
        evidence_strength=EvidenceStrength.MODERATE,
    )

    c_match_err = Stage6Coordinator(
        context_layer=_MatchRaisesTypeErrorFallback(),  # type: ignore[arg-type]
        uncertainty_layer=_AssessReturnsNonAssessment(),  # type: ignore[arg-type]
    )
    out_match_err = c_match_err.run(
        run_id="run_100_1",
        targets=["STAT1"],
        evidence_records=[rec],
        target_contexts={"STAT1": {"cell_type": "macrophage"}},
    )
    assert out_match_err.target_reports["STAT1"].rejected_evidence_ids == ["ev_100_1"]
    assert out_match_err.target_reports["STAT1"].uncertainty_assessment is not None

    c_non_bool = Stage6Coordinator(
        context_layer=_EvaluateNonBoolFallback(),  # type: ignore[arg-type]
        uncertainty_layer=_AssessReturnsNonAssessment(),  # type: ignore[arg-type]
    )
    out_non_bool = c_non_bool.run(
        run_id="run_100_2",
        targets=["STAT1"],
        evidence_records=[rec],
        target_contexts={"STAT1": {"cell_type": "macrophage"}},
    )
    assert out_non_bool.target_reports["STAT1"].accepted_evidence == [rec]
    assert out_non_bool.target_reports["STAT1"].uncertainty_assessment is not None


def test_coordinator_record_param_type_error_fallback_lines_150_151() -> None:
    @dataclass
    class _RecordParamRaisesTypeError:
        def match(self, record: Any, target_context: Any) -> bool:
            if isinstance(record, EvidenceRecord):
                raise TypeError("record signature rejected; fallback to (target_context, cand_dict)")
            return isinstance(record, dict) and isinstance(target_context, dict)

    rec = EvidenceRecord(
        evidence_id="ev_150_151",
        source_type="rna_seq",
        source_id="src_150_151",
        context={"cell_type": "macrophage"},
        evidence_type=EvidenceType.TRANSCRIPTOMIC,
        evidence_strength=EvidenceStrength.MODERATE,
    )

    coord = Stage6Coordinator(context_layer=_RecordParamRaisesTypeError())  # type: ignore[arg-type]
    out = coord.run(
        run_id="run_150_151",
        targets=["STAT1"],
        evidence_records=[rec],
        target_contexts={"STAT1": {"cell_type": "macrophage"}},
    )
    assert out.target_reports["STAT1"].accepted_evidence == [rec]
