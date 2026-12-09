from __future__ import annotations

from enum import Enum
import inspect
from typing import Any, Literal, get_args, get_origin

from hypothesis_engine_v0_1 import engine as engine_mod
from hypothesis_engine_v0_1.evidence_scoring import (
    EvidenceTier,
    map_score_to_tier,
    score_evidence_from_signals,
)
from hypothesis_engine_v0_1.evidence_tier_calibration import (
    CalibrationContext,
    calibrate_tier,
)
from hypothesis_engine_v0_1.schemas import (
    BiologicalContext,
    DataStatus,
    DecisionStatus,
    EvidenceStatus,
    HypothesisEngineInput,
    HypothesisEngineOutput,
    HypothesisEvaluation,
    InferenceMode,
    ModelPriorKnowledgeNote,
    TargetSpec,
)


def _sample_value_for_annotation(field_name: str, annotation: Any, *, sparse: bool) -> Any:
    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin is Literal and args:
        return args[0]

    if origin is not None:
        non_none = [a for a in args if a is not type(None)]
        if len(non_none) == 1:
            return _sample_value_for_annotation(field_name, non_none[0], sparse=sparse)
        if origin in (list, tuple, set):
            return []

    if isinstance(annotation, type) and issubclass(annotation, Enum):
        members = list(annotation)
        return members[0].value if members else None
    if annotation is str:
        if sparse:
            return ""
        if "cell" in field_name:
            return "macrophage"
        if "timepoint" in field_name:
            return "24h"
        if "oxygen" in field_name:
            return "1%"
        return "IL6_hypoxia_macrophage"
    if annotation is bool:
        return False
    if annotation is int:
        return 0 if sparse else 1
    if annotation is float:
        return 0.0 if sparse else 1.0
    if isinstance(annotation, type) and hasattr(annotation, "model_fields"):
        return _build_model_instance(annotation, sparse=sparse)
    return None


def _build_model_instance(model_cls: Any, *, sparse: bool) -> Any:
    kwargs: dict[str, Any] = {}
    for name, field in model_cls.model_fields.items():
        if field.is_required() or not sparse:
            kwargs[name] = _sample_value_for_annotation(name, field.annotation, sparse=sparse)
    return model_cls(**kwargs)


def _build_sample_input(*, sparse_context: bool) -> HypothesisEngineInput:
    kwargs: dict[str, Any] = {}
    field_names = set(HypothesisEngineInput.model_fields.keys())

    if "target" in field_names:
        kwargs["target"] = _build_model_instance(TargetSpec, sparse=False)

    if "context" in field_names:
        kwargs["context"] = _build_model_instance(BiologicalContext, sparse=sparse_context)

    if "observations" in field_names:
        kwargs["observations"] = []

    if "model_prior_notes" in field_names:
        kwargs["model_prior_notes"] = [_build_model_instance(ModelPriorKnowledgeNote, sparse=False)]

    for name, field in HypothesisEngineInput.model_fields.items():
        if name in kwargs or not field.is_required():
            continue
        kwargs[name] = _sample_value_for_annotation(name, field.annotation, sparse=sparse_context)

    return HypothesisEngineInput(**kwargs)


def test_e2e_run_hypothesis_engine_abstention_calibration():
    payload = _build_sample_input(sparse_context=True)
    output = engine_mod.run_hypothesis_engine(payload)

    assert isinstance(output, HypothesisEngineOutput)
    assert isinstance(output.mode, InferenceMode)
    assert len(output.hypotheses) > 0

    for h_id, ev in output.hypotheses.items():
        assert isinstance(ev, HypothesisEvaluation)
        assert ev.hypothesis_id == h_id
        assert ev.calibrated_tier in {EvidenceTier.LOW, EvidenceTier.MODERATE, EvidenceTier.HIGH}
        assert isinstance(ev.calibration_reasons, list)

        ctx = CalibrationContext(
            has_perturbation=False,
            context_matched=False,
            readout_matched=False,
            has_unresolved_contradiction=bool(
                ev.evidence_conflict or ev.evidence_status == EvidenceStatus.CONTRADICTED
            ),
            high_epistemic_uncertainty=bool(output.missing_context_fields),
        )
        sig_score = engine_mod._compute_signal_calibration_score(
            ev,
            context=ctx,
            has_conflict=ev.evidence_conflict,
        )
        assert 0.0 <= sig_score <= 1.0
        assert map_score_to_tier(sig_score) in {
            EvidenceTier.LOW,
            EvidenceTier.MODERATE,
            EvidenceTier.HIGH,
        }


def test_e2e_run_hypothesis_engine_deterministic_and_calibrated():
    payload = _build_sample_input(sparse_context=False)
    out_first = engine_mod.run_hypothesis_engine(payload)
    out_second = engine_mod.run_hypothesis_engine(payload)

    assert isinstance(out_first, HypothesisEngineOutput)
    assert out_first.mode == out_second.mode
    assert set(out_first.hypotheses.keys()) == set(out_second.hypotheses.keys())

    for h_id, ev1 in out_first.hypotheses.items():
        ev2 = out_second.hypotheses[h_id]
        assert ev1.calibrated_tier == ev2.calibrated_tier
        assert ev1.calibration_reasons == ev2.calibration_reasons
        assert ev1.calibrated_tier in {EvidenceTier.LOW, EvidenceTier.MODERATE, EvidenceTier.HIGH}

        raw_signal_score = score_evidence_from_signals(
            data_status=ev1.data_status,
            evidence_status=ev1.evidence_status,
            has_perturbation=True,
            context_matched=True,
            readout_matched=True,
            curated_records=len(ev1.supporting_evidence) + len(ev1.contradicting_evidence),
            has_unresolved_contradiction=bool(
                ev1.evidence_conflict
                or ev1.evidence_status == EvidenceStatus.CONTRADICTED
                or len(ev1.contradicting_evidence) > 0
            ),
            high_epistemic_uncertainty=False,
        )
        cal_ref = calibrate_tier(
            raw_signal_score,
            context=CalibrationContext(
                has_perturbation=True,
                context_matched=True,
                readout_matched=True,
                has_unresolved_contradiction=bool(
                    ev1.evidence_conflict
                    or ev1.evidence_status == EvidenceStatus.CONTRADICTED
                    or len(ev1.contradicting_evidence) > 0
                ),
                high_epistemic_uncertainty=False,
            ),
        )
        assert cal_ref.calibrated_tier in {
            EvidenceTier.LOW,
            EvidenceTier.MODERATE,
            EvidenceTier.HIGH,
        }
        if ev1.data_status == DataStatus.CONTRADICTED:
            assert ev1.decision_status == DecisionStatus.CONTRADICTED
        elif ev1.data_status == DataStatus.NOT_ASSESSED:
            assert ev1.decision_status == DecisionStatus.NOT_ASSESSED


def test_run_hypothesis_engine_callable_signature():
    params = list(inspect.signature(engine_mod.run_hypothesis_engine).parameters.keys())
    assert len(params) >= 1
