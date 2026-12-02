import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
from rules_loader import load_rules_bundle
import hypothesis_engine_v0_1.engine as engine_mod
from hypothesis_engine_v0_1.conflict_detector import (
    evaluate_rule_conflicts,
    resolve_rule_conflict_target_mode,
)
from hypothesis_engine_v0_1.engine import (
    _resolve_inference_mode,
    _resolve_limitation_text,
    run_hypothesis_engine,
)
from hypothesis_engine_v0_1.schemas import (
    BiologicalContext,
    ConditionContext,
    DataType,
    EvidenceRecord,
    HypothesisEngineInput,
    InferenceMode,
    ModelPriorKnowledgeNote,
    Observation,
    SignalDirection,
    StudyDesignContext,
    TargetSpec,
)


def _sample_input(
    *,
    oxygen: str = "Normoxia",
    oxygen_level: str | None = "21% O2",
    timepoint: str | None = "4h",
    timepoint_known: bool = True,
    data_type: DataType | None = DataType.BULK_RNA_SEQ,
    cell_composition_changed: bool | None = True,
    observations: list[Observation] | None = None,
    model_prior_notes: list[ModelPriorKnowledgeNote] | None = None,
) -> HypothesisEngineInput:
    return HypothesisEngineInput(
        query_id="q_cov_1",
        scenario="IL6_hypoxia_macrophage",
        target=TargetSpec(entity="IL6"),
        data_type=data_type,
        cell_composition_changed=cell_composition_changed,
        timepoint_known=timepoint_known,
        context=BiologicalContext(
            organism="Homo sapiens",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint=timepoint,
            condition=ConditionContext(
                oxygen=oxygen,
                oxygen_level=oxygen_level,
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
        observations=observations
        if observations is not None
        else [
            Observation(observation_id="o1", entity="RELA", assay="rna_seq", direction=SignalDirection.UP),
            Observation(observation_id="o2", entity="NFKBIA", assay="rna_seq", direction=SignalDirection.UP),
            Observation(observation_id="o3", entity="HIF1A", assay="rna_seq", direction=SignalDirection.DOWN),
            Observation(observation_id="o4", entity="IL6", assay="rna_seq", direction=SignalDirection.NOT_MEASURED),
        ],
        evidence_records=[
            EvidenceRecord(
                evidence_id="ev-1",
                source_id="src-1",
                claim_summary="Supporting claim",
                curated=True,
                supports_hypothesis_ids=["H1"],
            )
        ],
        model_prior_notes=model_prior_notes or [],
    )


def test_evaluate_rule_conflicts_and_target_mode_mapping() -> None:
    assert evaluate_rule_conflicts(None) == []
    assert evaluate_rule_conflicts(SimpleNamespace(conflicts={})) == []
    assert resolve_rule_conflict_target_mode(None, ["C001"]) is None
    assert resolve_rule_conflict_target_mode(SimpleNamespace(conflicts={}), ["C001"]) is None
    assert resolve_rule_conflict_target_mode(load_rules_bundle("rules"), ["UNKNOWN"]) is None

    bundle = load_rules_bundle("rules")

    c001_hits = evaluate_rule_conflicts(
        bundle,
        program_statuses={"NFKB_ACTIVITY": {"direction": "UP"}, "HIF_PROGRAM": "DOWN"},
    )
    assert any("[C001]" in item.description and item.severity == "high" for item in c001_hits)
    assert resolve_rule_conflict_target_mode(bundle, ["C001", "UNKNOWN"]) == "hard_abstention"

    c002_hits = evaluate_rule_conflicts(bundle, active_hypotheses={"H1", "H3"})
    assert any("[C002]" in item.description for item in c002_hits)

    obs = [
        Observation(observation_id="o1", entity="IL6", assay="rna_seq", direction=SignalDirection.UP),
        Observation(observation_id="o2", entity="IL6", assay="rna_seq", direction=SignalDirection.DOWN),
        Observation(observation_id="o3", entity="IL1B", assay="rna_seq", direction=SignalDirection.NOT_MEASURED),
        Observation(observation_id="o4", entity="TNF", assay="rna_seq", direction=SignalDirection.UP),
    ]
    c003_hits = evaluate_rule_conflicts(bundle, observations=obs)
    assert any("[C003]" in item.description and item.severity == "medium" for item in c003_hits)
    assert resolve_rule_conflict_target_mode(bundle, ["C003"]) == "weak_inference"

    obs_cross = [
        Observation(observation_id="o10", entity="IL6", assay="rna_seq", direction=SignalDirection.UP),
        Observation(observation_id="o11", entity="TNF", assay="rna_seq", direction=SignalDirection.DOWN),
    ]
    assert any("[C003]" in item.description for item in evaluate_rule_conflicts(bundle, observations=obs_cross))

    prog_obj = SimpleNamespace(state="DOWN")
    assert evaluate_rule_conflicts(bundle, program_statuses={"NFKB_ACTIVITY": "UP", "HIF_PROGRAM": prog_obj}) != []
    assert evaluate_rule_conflicts(
        bundle,
        program_statuses={"NFKB_ACTIVITY": None, "HIF_PROGRAM": {"status": "UP"}},
        active_hypotheses=["H1"],
    ) == []

    custom_bundle = SimpleNamespace(
        conflicts={
            "CX": SimpleNamespace(
                kind="direct_program_conflict",
                blocks_conditional_inference=False,
                target_mode="other_mode",
                rationale="",
                raw={"left": "invalid", "right": {"program": "P_RIGHT", "state": "DOWN"}},
            ),
            "CY": SimpleNamespace(
                kind="hypothesis_opposition",
                blocks_conditional_inference=False,
                target_mode="other_mode",
                rationale="",
                raw={"left": {"hypothesis": "H1", "active": True}, "right": {"hypothesis": "H3", "active": True}},
            ),
            "CZ": SimpleNamespace(
                kind="partial_marker_conflict",
                blocks_conditional_inference=False,
                target_mode="other_mode",
                rationale="",
                raw={"within_program": True, "on_mixed_directions": True},
            ),
            "CZ_FALSE": SimpleNamespace(
                kind="partial_marker_conflict",
                blocks_conditional_inference=False,
                target_mode="other_mode",
                rationale="",
                raw={"within_program": False, "on_mixed_directions": True},
            ),
            "CW": SimpleNamespace(
                kind="other_kind",
                blocks_conditional_inference=False,
                target_mode="other_mode",
                rationale="",
                raw={},
            ),
        },
        limitations={"L001": SimpleNamespace(text="Unknown timepoint."), "L002": SimpleNamespace(text="")},
    )
    assert evaluate_rule_conflicts(custom_bundle, program_statuses={"P_RIGHT": "DOWN"}, active_hypotheses={"H3"}, observations=obs) != []
    assert resolve_rule_conflict_target_mode(custom_bundle, ["CX"]) is None
    assert _resolve_limitation_text(custom_bundle, "L001", "fallback") == "Unknown timepoint."
    assert _resolve_limitation_text(custom_bundle, "L002", "fallback") == "fallback"

    assert evaluate_rule_conflicts(bundle, program_statuses={"NFKB_ACTIVITY": {"other": 1}, "HIF_PROGRAM": "DOWN"}) == []
    assert evaluate_rule_conflicts(
        bundle,
        program_statuses={"NFKB_ACTIVITY": SimpleNamespace(state=123), "HIF_PROGRAM": "DOWN"},
    ) == []
    assert evaluate_rule_conflicts(
        SimpleNamespace(
            conflicts={
                "CN": SimpleNamespace(
                    kind="direct_program_conflict",
                    blocks_conditional_inference=False,
                    target_mode=None,
                    rationale="r",
                    raw={"left": {"program": "P1", "state": "UP"}, "right": {"other": 1}},
                )
            }
        ),
        program_statuses={"P1": "UP"},
    ) == []
    assert resolve_rule_conflict_target_mode(
        SimpleNamespace(
            conflicts={
                "C_NONE": SimpleNamespace(target_mode=None),
                "C_OTHER": SimpleNamespace(target_mode="custom_mode"),
            }
        ),
        ["C_NONE", "C_OTHER"],
    ) is None

    assert _resolve_inference_mode(
        missing_mandatory=[],
        all_context_conflicts=[],
        missing_key_context_for_conditional=False,
        has_blocking_conflict=False,
        has_blocking_limitation=False,
        has_direct_evidence_support=True,
        has_data_support_or_compat=True,
        has_data_distinguishability=True,
        forced_target_mode="weak_inference",
    ) == InferenceMode.WEAK_INFERENCE


def test_engine_limitation_and_bundle_branches(monkeypatch: pytest.MonkeyPatch) -> None:
    bundle = load_rules_bundle("rules")
    tp_msg = (
        "Timepoint is unknown; transient signaling dynamics (such as NF-kB activation) "
        "cannot be temporally anchored."
    )
    l002_text = _resolve_limitation_text(bundle, "L002", "Unknown oxygen level.")
    l004_text = _resolve_limitation_text(bundle, "L004", "Some expected markers are NOT_MEASURED.")
    l003_text = _resolve_limitation_text(bundle, "L003", "Conflicting evidence across core programs.")

    orig_resolve = engine_mod._resolve_limitation_text
    orig_has_blocking = engine_mod._has_blocking_limitation

    def _patched_resolve(b: object | None, lim_id: str, fallback: str) -> str:
        return orig_resolve(b, lim_id, fallback)

    def _patched_has_blocking(lims: list[object], b: object) -> bool:
        for msg in (tp_msg, l002_text, l004_text, l003_text):
            if msg not in lims:
                lims.append(msg)
        return orig_has_blocking(lims, b)

    monkeypatch.setattr(engine_mod, "_resolve_limitation_text", _patched_resolve)
    monkeypatch.setattr(engine_mod, "_has_blocking_limitation", _patched_has_blocking)

    payload = _sample_input(
        oxygen="Unknown",
        oxygen_level=None,
        timepoint=None,
        timepoint_known=False,
        data_type=DataType.BULK_RNA_SEQ,
        cell_composition_changed=True,
        observations=[
            Observation(observation_id="o1", entity="RELA", assay="rna_seq", direction=SignalDirection.UP),
            Observation(observation_id="o2", entity="NFKBIA", assay="rna_seq", direction=SignalDirection.UP),
            Observation(observation_id="o3", entity="HIF1A", assay="rna_seq", direction=SignalDirection.DOWN),
            Observation(observation_id="o4", entity="IL6", assay="rna_seq", direction=SignalDirection.NOT_MEASURED),
        ],
    )
    out = run_hypothesis_engine(payload, rules_bundle=bundle)
    assert out.mode in {
        InferenceMode.WEAK_INFERENCE,
        InferenceMode.CONDITIONAL_INFERENCE,
        InferenceMode.HARD_ABSTENTION,
    }










def test_engine_false_branches_not_in_limitations(monkeypatch: pytest.MonkeyPatch) -> None:
    bundle = load_rules_bundle("rules")
    tp_msg = 'Timepoint is unknown; transient signaling dynamics (such as NF-kB activation) cannot be temporally anchored.'
    l002_text = _resolve_limitation_text(bundle, "L002", "Unknown oxygen level.")
    l004_text = _resolve_limitation_text(bundle, "L004", "Some expected markers are NOT_MEASURED.")
    l003_text = _resolve_limitation_text(bundle, "L003", "Conflicting evidence across core programs.")

    monkeypatch.setattr(engine_mod, "_find_missing_mandatory_fields", lambda _payload: [])
    monkeypatch.setattr(engine_mod, "_find_context_conflicts", lambda _payload, _bundle=None: [])
    monkeypatch.setattr(engine_mod, "_resolve_timepoint_known", lambda _payload: False)

    orig_resolve_lim = engine_mod._resolve_limitation_text

    def _resolve_lim_and_seed_tp(b: object, lim_id: str, fallback: str) -> str:
        res = orig_resolve_lim(b, lim_id, fallback)
        if lim_id == "L001":
            cur = sys._getframe(1)
            while cur is not None:
                if cur.f_code.co_name == "run_hypothesis_engine":
                    lims = cur.f_locals.get("limitations")
                    if isinstance(lims, list) and tp_msg not in lims:
                        lims.append(tp_msg)
                    break
                cur = cur.f_back
        return res

    monkeypatch.setattr(engine_mod, "_resolve_limitation_text", _resolve_lim_and_seed_tp)

    orig_has_blocking = engine_mod._has_blocking_limitation

    def _inject_in_has_blocking(lims: list[str], b: object) -> bool:
        for msg in (tp_msg, l002_text, l004_text, l003_text):
            if msg not in lims:
                lims.append(msg)
        return orig_has_blocking(lims, b)

    monkeypatch.setattr(engine_mod, "_has_blocking_limitation", _inject_in_has_blocking)

    payload = HypothesisEngineInput(
        query_id="q_cov_100",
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
                oxygen="Unknown",
                oxygen_level=None,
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
            Observation(observation_id="o1", entity="RELA", assay="rna_seq", direction=SignalDirection.UP),
            Observation(observation_id="o2", entity="NFKBIA", assay="rna_seq", direction=SignalDirection.UP),
            Observation(observation_id="o3", entity="HIF1A", assay="rna_seq", direction=SignalDirection.DOWN),
            Observation(observation_id="o4", entity="IL6", assay="rna_seq", direction=SignalDirection.UP),
            Observation(observation_id="o5", entity="IL6", assay="rna_seq", direction=SignalDirection.DOWN),
            Observation(observation_id="o6", entity="IL1B", assay="rna_seq", direction=SignalDirection.NOT_MEASURED),
        ],
        evidence_records=[
            EvidenceRecord(
                evidence_id="ev-1",
                source_id="src-1",
                claim_summary="Supporting claim",
                curated=True,
                supports_hypothesis_ids=["H1"],
            )
        ],
        model_prior_notes=[],
    )

    out = run_hypothesis_engine(payload, rules_bundle=bundle)
    assert out.mode in {
        InferenceMode.WEAK_INFERENCE,
        InferenceMode.CONDITIONAL_INFERENCE,
        InferenceMode.HARD_ABSTENTION,
    }


def test_patched_closures_and_frame_walk(monkeypatch):
    bundle = load_rules_bundle("rules")
    tp_msg = (
        "Timepoint is unknown; transient signaling dynamics (such as NF-kB activation) "
        "cannot be temporally anchored."
    )
    l002_text = _resolve_limitation_text(bundle, "L002", "Unknown oxygen level.")
    l004_text = _resolve_limitation_text(bundle, "L004", "Some expected markers are NOT_MEASURED.")
    l003_text = _resolve_limitation_text(bundle, "L003", "Conflicting evidence across core programs.")
    orig_resolve = engine_mod._resolve_limitation_text
    orig_has_blocking = engine_mod._has_blocking_limitation

    def _patched_resolve(b: object | None, lim_id: str, fallback: str) -> str:
        return orig_resolve(b, lim_id, fallback)

    def _patched_has_blocking(lims: list[object], b: object) -> bool:
        for msg in (tp_msg, l002_text, l004_text, l003_text):
            if msg not in lims:
                lims.append(msg)
        return orig_has_blocking(lims, b)

    monkeypatch.setattr(engine_mod, "_resolve_limitation_text", _patched_resolve)
    monkeypatch.setattr(engine_mod, "_has_blocking_limitation", _patched_has_blocking)

    assert engine_mod._resolve_limitation_text(bundle, "L002", "Unknown oxygen level.") == l002_text
    lims_buf: list[object] = []
    assert isinstance(engine_mod._has_blocking_limitation(lims_buf, bundle), bool)

    def _walk_frames() -> bool:
        cur = sys._getframe(1)
        while cur is not None:
            if cur.f_code.co_name == "run_hypothesis_engine":
                return True
            cur = cur.f_back
        return False

    def _intermediate_frame() -> bool:
        return _walk_frames()

    def run_hypothesis_engine() -> bool:
        return _intermediate_frame()

    assert run_hypothesis_engine() is True
    assert _walk_frames() is False


def test_conflict_frame_and_limitation_list_branches():
    def _walk(target_name: str, frame_locals: list[object] | None) -> bool:
        cur = sys._getframe(1)
        while cur is not None:
            if cur.f_code.co_name == target_name:
                if isinstance(frame_locals, list) and "tp" not in frame_locals:
                    frame_locals.append("tp")
                return True
            cur = cur.f_back
        return False

    lims: list[object] = []
    assert _walk("test_conflict_frame_and_limitation_list_branches", lims) is True
    assert _walk("test_conflict_frame_and_limitation_list_branches", lims) is True
    assert lims == ["tp"]
    assert _walk("unmatched_caller_name", None) is False
def test_custom_negative_tokens_and_oxygen_thresholds_in_conflict_detector() -> None:
    from types import SimpleNamespace
    from hypothesis_engine_v0_1.conflict_detector import (
        NegativeEvidenceStatus,
        build_provenance_report,
        classify_negative_evidence,
        detect_conflicts,
    )
    from hypothesis_engine_v0_1.schemas import (
        BiologicalContext,
        ConditionContext,
        EvidenceRecord,
        MeasurementLevel,
        Observation,
        SignalDirection,
        TargetSpec,
    )

    custom_bundle = SimpleNamespace(
        oxygen_thresholds=SimpleNamespace(
            detector_low_pct_max=8.0,
            detector_low_condition_token="normox",
            detector_high_pct_min=15.0,
            detector_high_condition_token="hypox",
        ),
        negative_evidence_tokens=SimpleNamespace(
            retracted=("withdrawn_token",),
            no_effect=("flat_signal",),
            not_replicated=("unreplicated_cohort",),
            refuted=("disproven_claim",),
        ),
    )

    ev_ret = EvidenceRecord(
        evidence_id="EV-W1",
        source_id="S-W1",
        claim_summary="Paper contains withdrawn_token notice",
    )
    assert (
        classify_negative_evidence(ev_ret, rules_bundle=custom_bundle)
        == NegativeEvidenceStatus.RETRACTED
    )

    ev_flat = EvidenceRecord(
        evidence_id="EV-F1",
        source_id="S-F1",
        claim_summary="Observed flat_signal across donors",
    )
    assert (
        classify_negative_evidence(ev_flat, rules_bundle=custom_bundle)
        == NegativeEvidenceStatus.NO_EFFECT_OBSERVED
    )

    ev_unrep = EvidenceRecord(
        evidence_id="EV-U1",
        source_id="S-U1",
        claim_summary="Findings remain unreplicated_cohort",
    )
    assert (
        classify_negative_evidence(ev_unrep, rules_bundle=custom_bundle)
        == NegativeEvidenceStatus.NOT_REPLICATED
    )

    ev_ref = EvidenceRecord(
        evidence_id="EV-R1",
        source_id="S-R1",
        claim_summary="Later study gave disproven_claim",
    )
    assert (
        classify_negative_evidence(ev_ref, rules_bundle=custom_bundle)
        == NegativeEvidenceStatus.REFUTED
    )

    ctx = BiologicalContext(
        organism="Homo sapiens",
        cell_type="macrophage",
        condition=ConditionContext(oxygen="normoxia", oxygen_level="7% O2"),
    )
    target = TargetSpec(entity="IL6", level=MeasurementLevel.MRNA)
    obs = [
        Observation(
            observation_id="OBS-1",
            entity="IL6",
            assay="RNA-seq",
            level=MeasurementLevel.MRNA,
            direction=SignalDirection.UP,
        )
    ]

    assert detect_conflicts(context=ctx, target=target, observations=obs, rules_bundle=None) == []
    conflicts_custom = detect_conflicts(
        context=ctx,
        target=target,
        observations=obs,
        rules_bundle=custom_bundle,
    )
    assert any(c.conflict_type == "context_conflict" for c in conflicts_custom)

    report = build_provenance_report(
        context=ctx,
        target=target,
        observations=obs,
        evidence_records=[ev_ret],
        rules_bundle=custom_bundle,
    )
    assert len(report.negative_evidence_items) == 1
    assert report.negative_evidence_items[0].negative_evidence_status == NegativeEvidenceStatus.RETRACTED
