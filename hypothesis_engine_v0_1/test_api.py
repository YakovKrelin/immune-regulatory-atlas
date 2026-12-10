from __future__ import annotations

from fastapi.testclient import TestClient

from hypothesis_engine_v0_1.api import create_app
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


class _CleanOverrideLLM:
    def render_markdown(self, *, system_prompt: str, user_payload_json: str) -> str:
        assert '"query_id": "Q-API-001"' in user_payload_json
        return (
            "### Route Summary\n"
            "- H2 is compatible with the observed HIF markers under hypoxia."
        )


class _CausalOverrideLLM:
    def render_markdown(self, *, system_prompt: str, user_payload_json: str) -> str:
        return "Under hypoxia, IL6 is elevated because of HIF1A stabilization."


def _sample_payload() -> dict:
    engine_input = HypothesisEngineInput(
        query_id="Q-API-001",
        data_type=DataType.PURIFIED_MACROPHAGE_CULTURE,
        cell_composition_changed=False,
        timepoint_known=True,
        target=TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        context=BiologicalContext(
            organism="Homo sapiens",
            cell_type="Macrophage",
            timepoint="12h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="1% O2",
                duration="12h",
            ),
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
    return {
        "engine_input": engine_input.model_dump(mode="json"),
        "max_bullets_per_section": 5,
        "strict_postprocess": True,
    }


def test_evaluate_and_render_deterministic_default() -> None:
    client = TestClient(create_app(llm_client=None))
    response = client.post(
        "/v0.1/hypothesis-engine/evaluate-and-render",
        json=_sample_payload(),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["used_llm"] is False
    assert body["validation_passed"] is True
    assert body["violations"] == []
    assert body["engine_output"]["query_id"] == "Q-API-001"
    assert "Q-API-001" in body["markdown"]
    assert len(body["input_hash"]) == 64
    assert len(body["output_hash"]) == 64
    assert body["explanation_hash"] is not None


def test_evaluate_and_render_with_llm_client_override() -> None:
    client = TestClient(create_app(llm_client=_CleanOverrideLLM()))
    response = client.post(
        "/v0.1/hypothesis-engine/evaluate-and-render",
        json=_sample_payload(),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["used_llm"] is True
    assert body["validation_passed"] is True
    assert "Route Summary" in body["markdown"]


def test_evaluate_and_render_strict_postprocess_returns_422_on_causal_claim() -> None:
    client = TestClient(create_app(llm_client=_CausalOverrideLLM()))
    payload = _sample_payload()
    payload["strict_postprocess"] = True

    response = client.post(
        "/v0.1/hypothesis-engine/evaluate-and-render",
        json=payload,
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert any("elevated because of" in v.lower() for v in detail["violations"])
    assert len(detail["input_hash"]) == 64
    assert len(detail["output_hash"]) == 64
# --- targeted-branch-tests (api) ---
from types import SimpleNamespace
import pytest
from hypothesis_engine_v0_1 import api as api_module
from hypothesis_engine_v0_1.schemas import HypothesisEngineInput, HypothesisEngineOutput


def test_api_get_llm_client_and_create_app_override():
    assert api_module.get_llm_client() is None
    dummy_llm = SimpleNamespace(render_markdown=lambda **kwargs: "stub")
    app = api_module.create_app(llm_client=dummy_llm)
    assert app is not None
    assert api_module.get_llm_client in app.dependency_overrides


def test_api_strict_postprocess_raises_422_on_violations(monkeypatch):
    bad_render = SimpleNamespace(
        markdown="bad output",
        used_llm=False,
        validation_passed=False,
        violations=["unsupported causal assertion"],
        explanation_hash="exp_hash",
    )
    valid_input = HypothesisEngineInput.model_validate(
        {
            "query_id": "q-api-422",
            "target": {"entity": "IL6", "role": "cytokine"},
            "context": {"organism": "Homo sapiens", "cell_type": "monocyte", "condition": {}},
            "observations": [],
        }
    )
    valid_output = HypothesisEngineOutput.model_construct(
        query_id="q-api-422",
        scenario="default",
        rule_set_version="0.1",
        summary="Stubbed output",
        hypotheses={},
        pairwise_relations=[],
        context_conflicts=[],
        rule_conflicts=[],
        discriminating_measurements=[],
        limitations=[],
        missing_mandatory_fields=[],
        program_statuses={},
    )
    monkeypatch.setattr(api_module, "run_hypothesis_engine", lambda inp: valid_output)
    monkeypatch.setattr(api_module, "render_hypothesis_report", lambda req, llm_client=None: bad_render)
    monkeypatch.setattr(api_module, "compute_canonical_sha256", lambda obj: "canon_hash")

    req_obj = SimpleNamespace(
        engine_input=valid_input,
        max_bullets_per_section=5,
        strict_postprocess=True,
    )
    with pytest.raises(api_module.HTTPException) as exc_info:
        api_module.evaluate_and_render_route(request=req_obj, llm_client=None)
    assert exc_info.value.status_code == 422

# --- targeted-branch-tests (api-routes) ---
from pathlib import Path as _TestPath
from types import SimpleNamespace
import pytest
from hypothesis_engine_v0_1 import api as api_module


def test_api_fixtures_reports_scoring_and_ui_branches(tmp_path, monkeypatch):
    # list_fixtures & load_fixture (valid and invalid paths)
    fixtures_res = api_module.list_fixtures()
    assert "fixtures" in fixtures_res

    valid_fixture = tmp_path / "sample.json"
    valid_fixture.write_text('{"ok": true}', encoding="utf-8")
    repo_root = _TestPath(api_module.__file__).resolve().parent.parent
    rel_fixture = valid_fixture.relative_to(repo_root).as_posix() if valid_fixture.is_relative_to(repo_root) else None

    if rel_fixture:
        assert api_module.load_fixture(rel_fixture) == {"ok": True}

    with pytest.raises(api_module.HTTPException) as bad_fix:
        api_module.load_fixture("../outside.txt")
    assert bad_fix.value.status_code == 400

    # list_reports & load_report (valid and invalid paths)
    reports_res = api_module.list_reports()
    assert "reports" in reports_res

    reports_dir = repo_root / "reports"
    reports_dir.mkdir(exist_ok=True)
    temp_report = reports_dir / "daily_report_branch_test.json"
    try:
        temp_report.write_text('{"report": 1}', encoding="utf-8")
        assert api_module.load_report(f"reports/{temp_report.name}") == {"report": 1}
    finally:
        if temp_report.exists():
            temp_report.unlink()

    with pytest.raises(api_module.HTTPException) as bad_rep:
        api_module.load_report("hypothesis_engine_v0_1/sample_input.json")
    assert bad_rep.value.status_code == 400

    # evaluate_scoring_endpoint: invalid payload -> 422
    with pytest.raises(api_module.HTTPException) as bad_score:
        api_module.evaluate_scoring_endpoint({"observations": "not-a-list"})
    assert bad_score.value.status_code == 422

    # create_app routes: '/' (found vs 404) and '/scoring/evaluate' (valid)
    web_dir = repo_root / "web"
    index_file = web_dir / "index.html"
    existed_before = index_file.exists()
    original_html = index_file.read_text(encoding="utf-8") if existed_before else None
    try:
        if index_file.exists():
            index_file.unlink()
        app_missing_ui = api_module.create_app()
        ui_route = next(r for r in app_missing_ui.routes if getattr(r, "path", None) == "/")
        with pytest.raises(api_module.HTTPException) as missing_ui_exc:
            ui_route.endpoint()
        assert missing_ui_exc.value.status_code == 404

        web_dir.mkdir(exist_ok=True)
        index_file.write_text("<html><body>OK</body></html>", encoding="utf-8")
        assert "OK" in ui_route.endpoint()
    finally:
        if existed_before and original_html is not None:
            web_dir.mkdir(exist_ok=True)
            index_file.write_text(original_html, encoding="utf-8")
        elif index_file.exists():
            index_file.unlink()

# --- targeted-branch-tests (api-final-lines) ---
from pathlib import Path as _FinalPath
from hypothesis_engine_v0_1 import api as api_module


def test_api_load_fixture_valid_and_scoring_valid_payload():
    repo_root = _FinalPath(api_module.__file__).resolve().parent.parent
    temp_fix = repo_root / "hypothesis_engine_v0_1" / "_tmp_branch_fixture.json"
    try:
        temp_fix.write_text('{"fixture_ok": true}', encoding="utf-8")
        loaded = api_module.load_fixture("hypothesis_engine_v0_1/_tmp_branch_fixture.json")
        assert loaded == {"fixture_ok": True}
    finally:
        if temp_fix.exists():
            temp_fix.unlink()

    scored = api_module.evaluate_scoring_endpoint({"observations": []})
    assert isinstance(scored, dict)
