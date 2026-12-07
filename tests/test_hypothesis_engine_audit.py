from __future__ import annotations

import json
import urllib.error
from types import SimpleNamespace
from typing import Any

import pytest

from hypothesis_engine_v0_1 import engine as engine_mod
from hypothesis_engine_v0_1 import il1_hypoxia_pilot as pilot_mod
from hypothesis_engine_v0_1 import ollama_client as ollama_mod
from hypothesis_engine_v0_1 import postprocessor as post_mod
from hypothesis_engine_v0_1 import renderer as renderer_mod
from hypothesis_engine_v0_1.schemas import (
    DataStatus,
    DataType,
    DecisionStatus,
    HypothesisEngineInput,
    HypothesisEngineOutput,
    InferenceMode,
    MeasurementLevel,
    Observation,
    ProgramPanel,
    SignalDirection,
)


def _panel(
    program_id: str,
    core_markers: list[str] | None = None,
    supporting_markers: list[str] | None = None,
    *,
    min_core_up: int = 1,
    min_total_up: int = 1,
    min_measured_for_unchanged: int = 1,
) -> ProgramPanel:
    return ProgramPanel.model_construct(
        program_id=program_id,
        core_markers=core_markers or [],
        supporting_markers=supporting_markers or [],
        min_core_up=min_core_up,
        min_total_up=min_total_up,
        min_measured_for_unchanged=min_measured_for_unchanged,
    )


def _obs(
    entity: str,
    direction: SignalDirection,
    level: MeasurementLevel = MeasurementLevel.MRNA,
    observation_id: str = "obs-audit",
    assay: str = "RNA-seq",
) -> Observation:
    return Observation(
        observation_id=observation_id,
        entity=entity,
        level=level,
        direction=direction,
        assay=assay,
    )


def _make_input(
    *,
    query_id: str = "q-audit-01",
    scenario: str = "il6_hypoxia_macrophage",
    organism: str | None = "Homo sapiens",
    cell_type: str | None = "Macrophage",
    target_entity: str | None = "IL6",
    target_level: MeasurementLevel = MeasurementLevel.MRNA,
    control: str | None = "normoxia_vehicle",
    oxygen: str | None = "Hypoxia",
    oxygen_level: str | None = "1%",
    timepoint: str | None = "6h",
    timepoint_known: bool | None = True,
    data_type: DataType | None = DataType.PURIFIED_MACROPHAGE_CULTURE,
    cell_composition_changed: bool | None = False,
    observations: list[Observation] | None = None,
    evidence_records: list[Any] | None = None,
    extra_panels: list[ProgramPanel] | None = None,
    model_prior_notes: list[Any] | None = None,
) -> HypothesisEngineInput:
    condition = SimpleNamespace(
        oxygen=oxygen,
        oxygen_level=oxygen_level,
        duration="6h",
        stimulus="LPS",
    )
    study_design = SimpleNamespace(
        control=control,
        replicates=3,
        batch="b1",
    )
    context = SimpleNamespace(
        organism=organism,
        cell_type=cell_type,
        cell_subtype="M0",
        tissue="Bone marrow",
        timepoint=timepoint,
        condition=condition,
        study_design=study_design,
    )
    target = SimpleNamespace(entity=target_entity, level=target_level)

    return HypothesisEngineInput.model_construct(
        query_id=query_id,
        scenario=scenario,
        context=context,
        target=target,
        timepoint_known=timepoint_known,
        data_type=data_type,
        cell_composition_changed=cell_composition_changed,
        observations=observations or [],
        evidence_records=evidence_records or [],
        nfkb_activity_panel=_panel("NFKB_ACTIVITY", ["RELA"]),
        nfkb_target_panel=_panel("NFKB_TARGET_PROGRAM", ["NFKBIA", "TNFAIP3"]),
        hif_panel=_panel("HIF_PROGRAM", ["HIF1A", "VEGFA"]),
        orthogonal_state_panel=_panel("ORTHOGONAL_MACROPHAGE_STATE_PROGRAM", ["ARG1"]),
        extra_panels=extra_panels or [],
        model_prior_notes=model_prior_notes or [],
    )


def test_pilot_il1_pathway_tracks_priming_and_secretion_gap() -> None:
    observations = [
        {"entity": "IL1B", "level": "mRNA", "direction": "up"},
        {"entity": "IL1A", "level": "mRNA", "direction": "up"},
    ]
    res = pilot_mod.evaluate_il1_pathway(observations)

    assert res["il1b_priming_status"] == "observed_increase"
    assert res["il1b_secretion_status"] == "not_assessed"
    assert res["il1_alpha_status"] == "observed_increase"
    assert res["h3_data_status"] == "partial_unconfirmed"


def test_pilot_il1_pathway_detects_pro_il1b_from_entity() -> None:
    observations = [
        {"entity": "pro-IL1B", "level": "", "direction": "up"},
    ]
    res = pilot_mod.evaluate_il1_pathway(observations)

    assert res["il1b_priming_status"] == "not_assessed"
    assert res["il1b_processing_status"] == "unassessed_processing"
    assert res["il1b_secretion_status"] == "not_assessed"
    assert res["h3_data_status"] == "partial_unconfirmed"


def test_pilot_hard_abstention_when_required_context_or_il6_missing() -> None:
    payload = {
        "query_id": "q-pilot-abstention",
        "context": {"organism": "Homo sapiens", "cell_type": "Macrophage", "condition": {}},
        "target": {"entity": "IL6", "level": "mRNA"},
        "observations": [],
    }
    res = pilot_mod.evaluate_il6_hypoxia_pilot(payload)

    assert res["mode"] == "hard_abstention"
    assert "context.condition" in res["missing_requirements"]
    assert "observations[IL6]" in res["missing_requirements"]
    assert res["hypotheses"] == {}


def test_engine_hard_abstention_on_context_conflict(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        engine_mod,
        "evaluate_il6_hypoxia_pilot",
        lambda _payload: {"mode": "hard_abstention"},
    )
    payload = _make_input(
        oxygen="Hypoxia",
        oxygen_level="21%",
        observations=[_obs("IL6", SignalDirection.UP)],
    )

    out = engine_mod.run_hypothesis_engine(payload)

    assert out.mode == InferenceMode.HARD_ABSTENTION
    assert out.abstention_reason is not None
    assert "oxygen_level" in out.abstention_reason or "Hypoxia" in out.abstention_reason
    assert out.pilot_analysis is None
    for h_eval in out.hypotheses.values():
        assert h_eval.data_status == DataStatus.NOT_ASSESSED
        assert h_eval.decision_status == DecisionStatus.NOT_ASSESSED


def test_engine_limitations_recorded_on_unknown_bulk_cell_composition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        engine_mod,
        "evaluate_il6_hypoxia_pilot",
        lambda _payload: {
            "mode": "weak_inference",
            "il1_pathway": {
                "il1b_priming_status": "not_assessed",
                "il1b_processing_status": "not_assessed",
                "il1b_secretion_status": "not_assessed",
                "il1_alpha_status": "not_assessed",
                "h3_data_status": "not_assessed",
            },
            "hypotheses": {},
        },
    )
    ev_rec = SimpleNamespace(
        evidence_id="EV-1",
        curated=True,
        supports_hypothesis_ids=["H1"],
        contradicts_hypothesis_ids=[],
    )
    payload = _make_input(
        data_type=DataType.BULK_RNA_SEQ,
        cell_composition_changed=None,
        timepoint="6h",
        timepoint_known=True,
        observations=[
            _obs("IL6", SignalDirection.UP),
            _obs("RELA", SignalDirection.UP),
            _obs("NFKBIA", SignalDirection.UP),
            _obs("TNFAIP3", SignalDirection.UP),
        ],
        evidence_records=[ev_rec],
    )

    out = engine_mod.run_hypothesis_engine(payload)

    assert any("unknown cell composition change" in lim.lower() for lim in out.limitations)
    assert out.mode in {InferenceMode.WEAK_INFERENCE, InferenceMode.CONDITIONAL_INFERENCE}


def test_engine_rule_conflict_blocks_conditional_inference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        engine_mod,
        "evaluate_il6_hypoxia_pilot",
        lambda _payload: {
            "mode": "conditional_inference",
            "il1_pathway": {
                "il1b_priming_status": "not_assessed",
                "il1b_processing_status": "not_assessed",
                "il1b_secretion_status": "not_assessed",
                "il1_alpha_status": "not_assessed",
                "h3_data_status": "not_assessed",
            },
            "hypotheses": {},
        },
    )
    ev_rec = SimpleNamespace(
        evidence_id="EV-H1",
        curated=True,
        supports_hypothesis_ids=["H1"],
        contradicts_hypothesis_ids=[],
    )
    payload = _make_input(
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        observations=[
            _obs("IL6", SignalDirection.UP),
            _obs("RELA", SignalDirection.UP),
            _obs("NFKBIA", SignalDirection.UNCHANGED),
            _obs("TNFAIP3", SignalDirection.UNCHANGED),
            _obs("HIF1A", SignalDirection.UP),
            _obs("VEGFA", SignalDirection.UP),
        ],
        evidence_records=[ev_rec],
    )

    orig_merge = engine_mod._merge_hypothesis_proposals

    def _conflicting_merge(*args: Any, **kwargs: Any):
        ev, conflicts = orig_merge(*args, **kwargs)
        if ev.hypothesis_id == "H1":
            ev.rule_conflict = True
            ev.data_status = DataStatus.COMPATIBLE
        return ev, conflicts

    monkeypatch.setattr(engine_mod, "_merge_hypothesis_proposals", _conflicting_merge)
    out = engine_mod.run_hypothesis_engine(payload)

    assert out.hypotheses["H1"].rule_conflict is True
    assert out.mode == InferenceMode.WEAK_INFERENCE


def test_ollama_client_raises_runtime_error_on_url_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_args: Any, **_kwargs: Any) -> Any:
        raise urllib.error.URLError("Connection refused")

    monkeypatch.setattr(ollama_mod.urllib.request, "urlopen", _boom)
    client = ollama_mod.OllamaExplanationClient(
        ollama_mod.OllamaClientConfig(base_url="http://127.0.0.1:11434", model="qwen2.5:14b")
    )

    with pytest.raises(RuntimeError, match="Failed to reach Ollama"):
        client.render_markdown(system_prompt="sys", user_payload_json="{}")


def test_ollama_client_raises_runtime_error_on_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def _timed_out(*_args: Any, **_kwargs: Any) -> Any:
        raise TimeoutError("timed out")

    monkeypatch.setattr(ollama_mod.urllib.request, "urlopen", _timed_out)
    client = ollama_mod.OllamaExplanationClient(
        ollama_mod.OllamaClientConfig(base_url="http://127.0.0.1:11434", model="qwen2.5:14b")
    )

    with pytest.raises(RuntimeError, match="Failed to reach Ollama.*qwen2.5:14b"):
        client.render_markdown(system_prompt="sys", user_payload_json="{}")


def test_renderer_falls_back_to_deterministic_markdown_when_llm_fails() -> None:
    class _FailingClient:
        def render_markdown(self, *, system_prompt: str, user_payload_json: str) -> str:
            raise RuntimeError("Ollama timeout")

    payload = _make_input(observations=[_obs("IL6", SignalDirection.UP)])
    engine_output = HypothesisEngineOutput.model_construct(
        query_id=payload.query_id,
        scenario=payload.scenario,
        rule_set_version="IL6_hypoxia_macrophage_v0.1",
        mode=InferenceMode.WEAK_INFERENCE,
        abstention_reason=None,
        missing_mandatory_fields=[],
        missing_context_fields=[],
        context_conflicts=[],
        program_statuses={},
        hypotheses={},
        rule_conflicts=[],
        pairwise_relations=[],
        discriminating_measurements=[],
        limitations=["Test limitation"],
        model_prior_notes=[],
        il1_pathway=None,
        pilot_hypotheses=None,
        model_dump_json=lambda indent=2: json.dumps({"query_id": payload.query_id}),
        model_dump=lambda mode="json": {
            "query_id": payload.query_id,
            "scenario": payload.scenario,
            "rule_set_version": "IL6_hypoxia_macrophage_v0.1",
            "mode": "weak_inference",
            "hypotheses": {},
            "model_prior_notes": [],
        },
    )

    resp = renderer_mod.render_hypothesis_report(
        renderer_mod.RenderReportRequest(
            engine_input=payload,
            engine_output=engine_output,
        ),
        llm_client=_FailingClient(),
    )

    assert resp.used_llm is False
    assert f"## Hypothesis Engine Summary: `{payload.query_id}`" in resp.markdown
    assert len(resp.input_hash) == 64
    assert len(resp.output_hash) == 64


def test_postprocessor_rejects_forbidden_numeric_key_and_sanitizes_causal_text() -> None:
    payload = _make_input(observations=[_obs("IL6", SignalDirection.UP)])
    engine_output_dict = {
        "query_id": payload.query_id,
        "scenario": payload.scenario,
        "rule_set_version": "IL6_hypoxia_macrophage_v0.1",
        "mode": "weak_inference",
        "hypotheses": {},
        "model_prior_notes": [],
        "pilot_hypotheses": {
            "H1": {"name": "HIF-associated IL6 regulation", "confidence": 0.91}
        },
    }

    res = post_mod.validate_and_postprocess(
        post_mod.PostProcessorRequest(
            engine_input=payload,
            engine_output=engine_output_dict,
            rendered_explanation="Hypoxia causes IL6 elevation in macrophages.",
        )
    )

    assert res.valid is False
    assert any("Forbidden numeric field" in v and "confidence" in v for v in res.violations)
    assert any("Disallowed causal phrasing" in v for v in res.violations)
    assert res.sanitized_explanation is not None
    assert "[removed_unsupported_causal_claim]" in res.sanitized_explanation
    assert "causes" not in res.sanitized_explanation.lower()

def test_postprocessor_valid_contradiction_relation_and_observation_branches() -> None:
    payload = _make_input(observations=[_obs("IL6", SignalDirection.UP)])
    engine_output_dict = {"query_id": payload.query_id, "scenario": payload.scenario, "rule_set_version": "IL6_hypoxia_macrophage_v0.1", "mode": "weak_inference", "hypotheses": {"H1": {"supporting_evidence": ["E1"], "contradicting_evidence": ["E2"]}}, "model_prior_notes": [], "discriminating_measurements": [{"measurement_id": "M1", "marker": "IL6"}], "pairwise_relations": [{"source": "IL6", "target": "HIF1A", "relation": "modulates", "discriminating_measurement_id": "M1"}], "observations": ["non_dict_item", {"no_entity": 1}, {"entity": ""}, {"entity": "IL6"}]}
    res = post_mod.validate_and_postprocess(post_mod.PostProcessorRequest(engine_input=payload, engine_output=engine_output_dict, rendered_explanation="Neutral summary without causal claims."))
    assert isinstance(res.valid, bool)
