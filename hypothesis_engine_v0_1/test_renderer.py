from __future__ import annotations

from hypothesis_engine_v0_1.engine import run_hypothesis_engine
from hypothesis_engine_v0_1.renderer import (
    RenderReportRequest,
    render_hypothesis_report,
)
from hypothesis_engine_v0_1.schemas import (
    BiologicalContext,
    ConditionContext,
    DataType,
    HypothesisEngineInput,
    MeasurementLevel,
    Observation,
    SignalDirection,
    StudyDesignContext,
    TargetSpec,
)


class _FakeSuccessLLM:
    def render_markdown(self, *, system_prompt: str, user_payload_json: str) -> str:
        assert "Do not change mode" in system_prompt
        assert '"query_id": "Q-REN-001"' in user_payload_json
        return (
            "### Concise Summary\n"
            "- H2 is compatible with the observed HIF program under hypoxia.\n"
            "- H1 is not supported by the current data at this timepoint."
        )


class _FakeCausalLLM:
    def render_markdown(self, *, system_prompt: str, user_payload_json: str) -> str:
        return "Under hypoxia, IL6 is elevated because of HIF1A stabilization."


class _FakeFailingLLM:
    def render_markdown(self, *, system_prompt: str, user_payload_json: str) -> str:
        raise RuntimeError("Local inference timeout")


def _sample_input() -> HypothesisEngineInput:
    return HypothesisEngineInput(
        query_id="Q-REN-001",
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        context=BiologicalContext(
            organism="Homo sapiens",
            cell_type="Macrophage",
            timepoint="12h",
            condition=ConditionContext(oxygen="Hypoxia", oxygen_level="1% O2", duration="12h"),
            study_design=StudyDesignContext(control="Normoxia"),
        ),
        observations=[
            Observation(
                observation_id="OBS-1",
                entity="VEGFA",
                assay="RNA-seq",
                level=MeasurementLevel.MRNA,
                direction=SignalDirection.UP,
                timepoint="12h",
            ),
            Observation(
                observation_id="OBS-2",
                entity="SLC2A1",
                assay="RNA-seq",
                level=MeasurementLevel.MRNA,
                direction=SignalDirection.UP,
                timepoint="12h",
            ),
        ],
    )


def test_deterministic_fallback_when_no_llm_client() -> None:
    engine_input = _sample_input()
    engine_output = run_hypothesis_engine(engine_input)

    res = render_hypothesis_report(
        RenderReportRequest(engine_input=engine_input, engine_output=engine_output),
        llm_client=None,
    )

    assert res.used_llm is False
    assert res.validation_passed is True
    assert res.violations == []
    assert "Q-REN-001" in res.markdown
    assert res.explanation_hash is not None


def test_mock_llm_client_renders_clean_markdown() -> None:
    engine_input = _sample_input()
    engine_output = run_hypothesis_engine(engine_input)

    res = render_hypothesis_report(
        RenderReportRequest(engine_input=engine_input, engine_output=engine_output),
        llm_client=_FakeSuccessLLM(),
    )

    assert res.used_llm is True
    assert res.validation_passed is True
    assert res.violations == []
    assert "H2 is compatible" in res.markdown


def test_postprocessor_sanitizes_causal_claims_from_llm() -> None:
    engine_input = _sample_input()
    engine_output = run_hypothesis_engine(engine_input)

    res = render_hypothesis_report(
        RenderReportRequest(engine_input=engine_input, engine_output=engine_output),
        llm_client=_FakeCausalLLM(),
    )

    assert res.used_llm is True
    assert res.validation_passed is False
    assert any("elevated because of" in v.lower() for v in res.violations)
    assert "[removed_unsupported_causal_claim]" in res.markdown


def test_failing_llm_falls_back_to_deterministic_markdown() -> None:
    engine_input = _sample_input()
    engine_output = run_hypothesis_engine(engine_input)

    res = render_hypothesis_report(
        RenderReportRequest(engine_input=engine_input, engine_output=engine_output),
        llm_client=_FakeFailingLLM(),
    )

    assert res.used_llm is False
    assert res.validation_passed is True
    assert "Hypothesis Engine Summary: `Q-REN-001`" in res.markdown

def test_renderer_abstention_missing_fields_and_conflicts_sections() -> None:
    from hypothesis_engine_v0_1.schemas import DataStatus, RuleConflict

    engine_input = _sample_input()
    engine_output = run_hypothesis_engine(engine_input)
    engine_output.abstention_reason = "Missing mandatory fields."
    engine_output.missing_mandatory_fields = ["context.organism"]
    engine_output.context_conflicts = ["Oxygen mismatch"]
    engine_output.rule_conflicts = [
        RuleConflict(
            rule_ids=["R002", "R004"],
            affected_hypothesis_ids=["H1"],
            selected_status=DataStatus.COMPATIBLE,
            discarded_status=DataStatus.NOT_SUPPORTED_BY_DATA,
            reason="Test conflict",
        )
    ]

    res = render_hypothesis_report(
        RenderReportRequest(engine_input=engine_input, engine_output=engine_output),
        llm_client=None,
    )
    assert "Missing mandatory fields." in res.markdown
    assert "context.organism" in res.markdown
    assert "### Conflicts" in res.markdown
    assert "Oxygen mismatch" in res.markdown

def test_renderer_empty_optional_sections_branches() -> None:
    from hypothesis_engine_v0_1.renderer import render_deterministic_markdown
    from hypothesis_engine_v0_1.schemas import HypothesisEngineOutput, InferenceMode

    minimal_out = HypothesisEngineOutput(
        query_id="Q-REN-EMPTY",
        scenario="IL6_hypoxia_macrophage",
        rule_set_version="v0.1",
        mode=InferenceMode.WEAK_INFERENCE,
        program_statuses={},
        hypotheses={},
        pairwise_relations=[],
        discriminating_measurements=[],
        limitations=[],
    )
    md = render_deterministic_markdown(minimal_out)
    assert "Q-REN-EMPTY" in md
    assert "### Hypotheses" not in md
    assert "### Pairwise Relations" not in md
    assert "### Priority Measurements" not in md
    assert "### Limitations" not in md
# --- targeted-branch-tests (renderer) ---
from types import SimpleNamespace
from hypothesis_engine_v0_1 import renderer as renderer_module
from hypothesis_engine_v0_1.schemas import HypothesisEngineOutput


def test_renderer_optional_sections_and_limitations():
    output = HypothesisEngineOutput.model_construct(
        query_id="q-renderer-branch-test",
        scenario="default",
        rule_set_version="0.1",
        rules_bundle_hash="bundlehash01",
        mode=SimpleNamespace(value="conditional"),
        summary="Test summary",
        missing_mandatory_fields=["context.tissue"],
        program_statuses={"HIF_AXIS": SimpleNamespace(value="active")},
        hypotheses={
            "H1": SimpleNamespace(
                hypothesis_id="H1",
                name="Hypoxia drive",
                data_status=SimpleNamespace(value="supported"),
                decision_status=SimpleNamespace(value="advance"),
                evidence_status=SimpleNamespace(value="moderate"),
            )
        },
        pairwise_relations=[
            SimpleNamespace(
                hypotheses=["H1", "H2"],
                relation=SimpleNamespace(value="compatible"),
                reason="consistent direction",
            )
        ],
        context_conflicts=["conflicting oxygen condition"],
        rule_conflicts=[
            SimpleNamespace(
                affected_hypothesis_ids=["H1"],
                selected_status=SimpleNamespace(value="advance"),
                discarded_status=SimpleNamespace(value="hold"),
            )
        ],
        discriminating_measurements=[
            SimpleNamespace(
                priority=1,
                measurement_id="M1",
                measurement="IL6 secretion",
                recommended_assays=["ELISA"],
            )
        ],
        limitations=["Small sample size"],
    )

    rendered = renderer_module.render_deterministic_markdown(output, max_bullets=2)
    assert "Program Statuses" in rendered
    assert "Pairwise Relations" in rendered
    assert "Conflicts" in rendered
    assert "Priority Measurements" in rendered
    assert "Limitations" in rendered

    output_no_lim = HypothesisEngineOutput.model_construct(
        query_id="q-renderer-no-lim",
        scenario="default",
        rule_set_version="0.1",
        rules_bundle_hash=None,
        mode=SimpleNamespace(value="weak"),
        summary="No lims",
        missing_mandatory_fields=[],
        program_statuses={},
        hypotheses={},
        pairwise_relations=[],
        context_conflicts=[],
        rule_conflicts=[],
        discriminating_measurements=[],
        limitations=[],
    )
    rendered_no_lim = renderer_module.render_deterministic_markdown(output_no_lim, max_bullets=2)
    assert "Limitations" not in rendered_no_lim
