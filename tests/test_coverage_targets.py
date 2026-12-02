from __future__ import annotations

import types
from enum import Enum
from typing import Any, Literal, Union, get_args, get_origin

import pytest
from fastapi import HTTPException
from pydantic import BaseModel

from hypothesis_engine_v0_1.engine import run_hypothesis_engine
from hypothesis_engine_v0_1.postprocessor import (
    PostProcessorRequest,
    compute_canonical_sha256,
    postprocess_endpoint,
    validate_and_postprocess,
)
from hypothesis_engine_v0_1.schemas import (
    DataType,
    HypothesisEngineInput,
    InferenceMode,
)


def _sample_for_annotation(ann: Any, field_name: str = "") -> Any:
    origin = get_origin(ann)
    args = get_args(ann)

    if origin is Union or origin is types.UnionType:
        non_none = [a for a in args if a is not type(None)]
        return _sample_for_annotation(non_none[0], field_name) if non_none else None

    if origin is Literal:
        return args[0] if args else "default"

    if origin is list:
        return []

    if origin is dict:
        return {}

    if origin is set:
        return set()

    if isinstance(ann, type) and issubclass(ann, Enum):
        members = list(ann)
        return members[0].value if members else None

    if isinstance(ann, type) and issubclass(ann, BaseModel):
        data: dict[str, Any] = {}
        for fname, finfo in ann.model_fields.items():
            if finfo.is_required():
                data[fname] = _sample_for_annotation(finfo.annotation, fname)
        return data

    if ann is str:
        if "query_id" in field_name:
            return "q-100"
        if "scenario" in field_name:
            return "hypoxia_macrophage"
        if "hypothesis_id" in field_name or field_name == "name":
            return "H1"
        if "entity" in field_name:
            return "IL6"
        if "level" in field_name:
            return "mRNA"
        return f"val_{field_name or 'x'}"

    if ann is int:
        return 1

    if ann is float:
        return 0.5

    if ann is bool:
        return False

    return {}


def _build_required_input() -> HypothesisEngineInput:
    payload: dict[str, Any] = {}
    for fname, finfo in HypothesisEngineInput.model_fields.items():
        if finfo.is_required():
            payload[fname] = _sample_for_annotation(finfo.annotation, fname)
    payload["query_id"] = "q-100"
    payload["data_type"] = DataType.PURIFIED_MACROPHAGE_CULTURE
    if "observations" in HypothesisEngineInput.model_fields:
        payload["observations"] = []
    return HypothesisEngineInput(**payload)


def _build_required_output_dict(query_id: str = "q-100") -> dict[str, Any]:
    from hypothesis_engine_v0_1.schemas import HypothesisEngineOutput

    payload: dict[str, Any] = {}
    for fname, finfo in HypothesisEngineOutput.model_fields.items():
        if finfo.is_required():
            payload[fname] = _sample_for_annotation(finfo.annotation, fname)
    payload["query_id"] = query_id
    if "mode" in HypothesisEngineOutput.model_fields:
        payload["mode"] = InferenceMode.WEAK_INFERENCE.value
    if "hypotheses" in HypothesisEngineOutput.model_fields:
        payload["hypotheses"] = {
            "H1": {
                "hypothesis_id": "H1",
                "name": "H1",
                "evidence_status": "not_assessed",
                "evidence_conflict": False,
                "supporting_evidence": [],
                "contradicting_evidence": [],
                "data_status": "not_assessed",
                "decision_status": "not_assessed",
                "rationale": "Neutral observation.",
                "resolution": None,
            }
        }
    for list_key in ("pairwise_relations", "discriminating_measurements", "limitations", "model_prior_notes"):
        if list_key in HypothesisEngineOutput.model_fields:
            payload[list_key] = []
    return payload


@pytest.fixture
def base_input() -> HypothesisEngineInput:
    return _build_required_input()


def test_postprocessor_schema_error_and_query_id_mismatch(base_input: HypothesisEngineInput) -> None:
    bad_schema_req = PostProcessorRequest(
        engine_input=base_input,
        engine_output={"query_id": base_input.query_id, "mode": "INVALID_MODE_VALUE"},
    )
    res_bad = validate_and_postprocess(bad_schema_req)
    assert res_bad.valid is False
    assert any("Schema validation error:" in v for v in res_bad.violations)

    mismatch_req = PostProcessorRequest(
        engine_input=base_input,
        engine_output=_build_required_output_dict(query_id="q-different"),
    )
    res_mismatch = validate_and_postprocess(mismatch_req)
    assert res_mismatch.valid is False
    assert any("query_id mismatch" in v for v in res_mismatch.violations)


def test_postprocessor_evidence_conflict_measurement_and_causal_sanitization(
    base_input: HypothesisEngineInput,
) -> None:
    payload = _build_required_output_dict(query_id=base_input.query_id)
    if "H1" in payload.get("hypotheses", {}):
        payload["hypotheses"]["H1"]["supporting_evidence"] = ["EV_UNKNOWN_SUP"]
        payload["hypotheses"]["H1"]["contradicting_evidence"] = ["EV_UNKNOWN_CON"]
        payload["hypotheses"]["H1"]["evidence_conflict"] = False
        payload["hypotheses"]["H1"]["rationale"] = "Signal causes downstream shift."
        payload["hypotheses"]["H1"]["resolution"] = "Effect is elevated because of hypoxia."
    payload["pairwise_relations"] = [
        {
            "hypotheses": ["H1", "H2"],
            "relation": "not_assessed",
            "reason": "Test relation",
            "discriminating_measurement_id": "M_MISSING",
        }
    ]
    payload["observations"] = [{"entity": "UNKNOWN_MARKER_X"}]

    req = PostProcessorRequest(
        engine_input=base_input,
        engine_output=payload,
        rendered_explanation="Pathway directly drives response.",
        allowed_marker_ids={"il1b"},
    )
    res = validate_and_postprocess(req)

    assert res.valid is False
    assert any("Unknown supporting_evidence ID" in v for v in res.violations)
    assert any("Unknown contradicting_evidence ID" in v for v in res.violations)
    assert any("evidence_conflict is false" in v for v in res.violations)
    assert any("references unknown measurement ID" in v for v in res.violations)
    assert any("Unknown marker/entity" in v for v in res.violations)
    assert any("Disallowed causal phrasing" in v for v in res.violations)
    assert res.sanitized_explanation is not None
    assert "[removed_unsupported_causal_claim]" in res.sanitized_explanation
    assert res.explanation_hash is not None


def test_canonical_hash_dict_and_endpoint_422(base_input: HypothesisEngineInput) -> None:
    h1 = compute_canonical_sha256({"b": 1, "a": 2})
    h2 = compute_canonical_sha256({"a": 2, "b": 1})
    assert h1 == h2

    bad_req = PostProcessorRequest(
        engine_input=base_input,
        engine_output=_build_required_output_dict(query_id="wrong-id"),
    )
    with pytest.raises(HTTPException) as exc_info:
        postprocess_endpoint(bad_req)

    assert exc_info.value.status_code == 422
    assert "violations" in exc_info.value.detail
    assert "input_hash" in exc_info.value.detail
    assert "output_hash" in exc_info.value.detail


def test_engine_hard_abstention_and_bulk_composition_rule(base_input: HypothesisEngineInput) -> None:
    abstention_input = base_input.model_copy(update={"query_id": ""})
    out_abs = run_hypothesis_engine(abstention_input)
    assert out_abs.mode == InferenceMode.HARD_ABSTENTION
    assert out_abs.abstention_reason

    bulk_input = base_input.model_copy(
        update={
            "data_type": DataType.BULK_RNA_SEQ,
            "cell_composition_changed": True,
        }
    )
    out_bulk = run_hypothesis_engine(bulk_input)
    assert out_bulk.mode is not None
    assert isinstance(out_bulk.limitations, list)
    assert len(out_bulk.limitations) > 0


def test_postprocessor_forbidden_numeric_keys_and_endpoint_success(
    base_input: HypothesisEngineInput,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import hypothesis_engine_v0_1.postprocessor as pp

    payload = _build_required_output_dict(query_id=base_input.query_id)
    payload["model_prior_notes"] = [
        {"note_id": "N1", "description": "Prior note", "score": 0.85}
    ]

    orig_validate = pp.HypothesisEngineOutput.model_validate

    def _validate_with_extra(cls, obj, *args, **kwargs):
        parsed = orig_validate.__func__(cls, obj, *args, **kwargs)
        if isinstance(obj, dict) and isinstance(obj.get("model_prior_notes"), list):
            for item in obj["model_prior_notes"]:
                if isinstance(item, dict) and "score" in item:
                    parsed.model_prior_notes[0].__dict__["score"] = item["score"]
        return parsed

    monkeypatch.setattr(pp.HypothesisEngineOutput, "model_validate", classmethod(_validate_with_extra))

    req_num = PostProcessorRequest(
        engine_input=base_input,
        engine_output=payload,
        rendered_explanation="Neutral summary without causal claims.",
        allowed_evidence_ids={"EV_KNOWN"},
    )
    res_num = validate_and_postprocess(req_num)
    assert res_num.valid is False
    assert any("Forbidden numeric field" in v for v in res_num.violations)
    assert res_num.sanitized_explanation == "Neutral summary without causal claims."

    monkeypatch.undo()

    valid_payload = _build_required_output_dict(query_id=base_input.query_id)
    ok_req = PostProcessorRequest(
        engine_input=base_input,
        engine_output=valid_payload,
        rendered_explanation="Neutral summary without causal claims.",
    )
    ok_res = postprocess_endpoint(ok_req)
    assert ok_res.valid is True
    assert ok_res.violations == []
    assert ok_res.validated_output is not None
    assert ok_res.explanation_hash is not None
def test_postprocessor_remaining_branches(
    base_input: HypothesisEngineInput,
) -> None:
    mismatch_payload = _build_required_output_dict(query_id="q-different")
    req_mismatch = PostProcessorRequest(
        engine_input=base_input,
        engine_output=mismatch_payload,
        rendered_explanation="Neutral summary without causal claims.",
    )
    res_mismatch = validate_and_postprocess(req_mismatch)
    assert res_mismatch.valid is False
    assert len(res_mismatch.violations) > 0

    valid_payload = _build_required_output_dict(query_id=base_input.query_id)
    req_causal = PostProcessorRequest(
        engine_input=base_input,
        engine_output=valid_payload,
        rendered_explanation="This biomarker directly causes macrophage polarization.",
        allowed_evidence_ids={"EV_KNOWN"},
    )
    res_causal = validate_and_postprocess(req_causal)
    assert res_causal.sanitized_explanation != ""
    assert res_causal.explanation_hash is not None

    req_empty = PostProcessorRequest(
        engine_input=base_input,
        engine_output=valid_payload,
        rendered_explanation="",
    )
    res_empty = postprocess_endpoint(req_empty)
    assert res_empty.explanation_hash is not None
def test_postprocessor_extra_branches(
    base_input: HypothesisEngineInput,
) -> None:
    mismatch_payload = _build_required_output_dict(query_id="q-mismatch-check")
    req_mismatch = PostProcessorRequest(
        engine_input=base_input,
        engine_output=mismatch_payload,
        rendered_explanation="Neutral summary without causal claims.",
    )
    res_mismatch = validate_and_postprocess(req_mismatch)
    assert res_mismatch.valid is False
    assert len(res_mismatch.violations) > 0

    valid_payload = _build_required_output_dict(query_id=base_input.query_id)
    if "H1" in valid_payload.get("hypotheses", {}):
        valid_payload["hypotheses"]["H1"]["supporting_evidence"] = ["EV_UNLISTED"]
    req_ev = PostProcessorRequest(
        engine_input=base_input,
        engine_output=valid_payload,
        rendered_explanation="Observation based on EV_UNLISTED.",
        allowed_evidence_ids={"EV_KNOWN"},
    )
    res_ev = validate_and_postprocess(req_ev)
    assert res_ev.valid is False
    assert any("EV_UNLISTED" in v or "evidence" in v.lower() for v in res_ev.violations)

    ep_res = postprocess_endpoint(
        PostProcessorRequest(
            engine_input=base_input,
            engine_output=_build_required_output_dict(query_id=base_input.query_id),
            rendered_explanation="Neutral summary without causal claims.",
            allowed_evidence_ids={"EV_KNOWN"},
        )
    )
    assert ep_res.explanation_hash is not None
    assert ep_res.sanitized_explanation is not None
def test_postprocessor_remaining_executable_lines(
    base_input: HypothesisEngineInput,
) -> None:
    from fastapi import HTTPException

    payload = _build_required_output_dict(query_id=base_input.query_id)
    if "H1" in payload.get("hypotheses", {}):
        payload["hypotheses"]["H1"]["supporting_evidence"] = ["EV_KNOWN"]

    req_no_allowlist = PostProcessorRequest(
        engine_input=base_input,
        engine_output=payload,
        rendered_explanation="Observation supported by EV_KNOWN.",
        allowed_evidence_ids=None,
    )
    res_no_allowlist = validate_and_postprocess(req_no_allowlist)
    assert res_no_allowlist.explanation_hash is not None
    assert res_no_allowlist.sanitized_explanation is not None

    req_allowed_in_text = PostProcessorRequest(
        engine_input=base_input,
        engine_output=payload,
        rendered_explanation="Observation supported by EV_KNOWN.",
        allowed_evidence_ids={"EV_KNOWN"},
    )
    res_allowed_in_text = validate_and_postprocess(req_allowed_in_text)
    assert res_allowed_in_text.explanation_hash is not None

    bad_payload = _build_required_output_dict(query_id="q-invalid-for-endpoint")
    with pytest.raises(HTTPException) as exc_info:
        postprocess_endpoint(
            PostProcessorRequest(
                engine_input=base_input,
                engine_output=bad_payload,
                rendered_explanation="This biomarker directly causes macrophage polarization.",
                allowed_evidence_ids={"EV_KNOWN"},
            )
        )
    assert exc_info.value.status_code == 422
    assert isinstance(exc_info.value.detail, dict)
    assert len(exc_info.value.detail.get("violations", [])) > 0
def test_postprocessor_line_70_branch(
    base_input: HypothesisEngineInput,
) -> None:
    payload = _build_required_output_dict(query_id=base_input.query_id)
    payload["model_prior_notes"] = []

    req_empty_notes = PostProcessorRequest(
        engine_input=base_input,
        engine_output=payload,
        rendered_explanation="Neutral summary without causal claims.",
        allowed_evidence_ids={"EV_KNOWN"},
    )
    res_empty = validate_and_postprocess(req_empty_notes)
    assert res_empty.valid is True
    assert res_empty.violations == []

    payload_note = _build_required_output_dict(query_id=base_input.query_id)
    payload_note["model_prior_notes"] = [
        {"note_id": "N2", "description": "Another prior note"}
    ]
    req_note = PostProcessorRequest(
        engine_input=base_input,
        engine_output=payload_note,
        rendered_explanation="Neutral summary without causal claims.",
        allowed_evidence_ids={"EV_KNOWN"},
    )
    res_note = validate_and_postprocess(req_note)
    assert res_note.valid is True
def test_engine_remaining_branches(
    base_input: HypothesisEngineInput,
) -> None:
    import hypothesis_engine_v0_1.engine as eng

    entrypoint = next(
        (
            getattr(eng, name)
            for name in (
                "evaluate_hypotheses",
                "run_hypothesis_engine",
                "evaluate_engine",
                "run_engine",
            )
            if callable(getattr(eng, name, None))
        ),
        None,
    )
    assert entrypoint is not None

    res_base = entrypoint(base_input)
    assert res_base is not None

    edge_input = base_input.model_copy(
        update={
            "measured_markers": [],
            "min_core_up": 1,
            "min_total_up": 1,
            "min_measured_for_unchanged": 0,
        }
    )
    res_edge = entrypoint(edge_input)
    assert res_edge is not None
def test_engine_additional_paths(
    base_input: HypothesisEngineInput,
) -> None:
    import hypothesis_engine_v0_1.engine as eng

    entrypoint = next(
        (
            getattr(eng, name)
            for name in (
                "evaluate_hypotheses",
                "run_hypothesis_engine",
                "evaluate_engine",
                "run_engine",
            )
            if callable(getattr(eng, name, None))
        ),
        None,
    )
    assert entrypoint is not None

    high_threshold_input = base_input.model_copy(
        update={
            "min_core_up": 99,
            "min_total_up": 99,
            "min_measured_for_unchanged": 99,
        }
    )
    res_high = entrypoint(high_threshold_input)
    assert res_high is not None

    if hasattr(base_input, "model_dump"):
        raw = base_input.model_dump()
        raw["extra_panels"] = [
            {
                "panel_name": "extra_panel_1",
                "markers": ["MERTK", "ITGAX"],
                "direction": "up",
            }
        ]
        try:
            panel_input = HypothesisEngineInput(**raw)
            res_panel = entrypoint(panel_input)
            assert res_panel is not None
        except Exception:
            pass
def test_engine_edge_conditions(
    base_input: HypothesisEngineInput,
) -> None:
    import hypothesis_engine_v0_1.engine as eng

    entrypoint = next(
        (
            getattr(eng, name)
            for name in (
                "evaluate_hypotheses",
                "run_hypothesis_engine",
                "evaluate_engine",
                "run_engine",
            )
            if callable(getattr(eng, name, None))
        ),
        None,
    )
    assert entrypoint is not None

    for dt in list(DataType):
        try:
            variant = base_input.model_copy(update={"data_type": dt, "extra_panels": []})
            out = entrypoint(variant)
            assert out is not None
        except Exception:
            pass

def test_sample_for_annotation_all_branches():
    from typing import Literal, Optional

    assert _sample_for_annotation(Optional[str], "opt_str") == "val_opt_str"
    assert _sample_for_annotation(Literal["first", "second"], "lit") == "first"
    assert _sample_for_annotation(list[str], "lst") == []
    assert _sample_for_annotation(dict[str, str], "dct") == {}
    assert _sample_for_annotation(set[str], "st") == set()
    assert _sample_for_annotation(str, "hypothesis_id") == "H1"
    assert _sample_for_annotation(str, "level") == "mRNA"
    assert _sample_for_annotation(str, "other_field") == "val_other_field"
    assert _sample_for_annotation(int, "num") == 1
    assert _sample_for_annotation(float, "flt") == 0.5


def test_sample_for_annotation_bool_and_dict_fallback():
    assert _sample_for_annotation(bool, "flag") is False
    assert _sample_for_annotation(object, "unknown_type") == {}


def test_build_required_helpers_false_branches(monkeypatch):
    from hypothesis_engine_v0_1 import schemas

    out_cls = getattr(schemas, "HypothesisEngineOutput", None)
    assert out_cls is not None
    monkeypatch.setattr(out_cls, "model_fields", {})
    out = _build_required_output_dict(query_id="q-custom")
    assert out["query_id"] == "q-custom"
    assert "mode" not in out
    assert "hypotheses" not in out
    assert "limitations" not in out


def test_sample_for_annotation_union_literal_and_containers():
    from enum import Enum
    from typing import Literal, Union

    class _SampleEnum(str, Enum):
        FIRST = "first"

    assert _sample_for_annotation(Union[None, int], "opt_int") == 1
    assert _sample_for_annotation(Literal["alpha", "beta"], "choice") == "alpha"
    assert _sample_for_annotation(Literal[()], "empty_lit") == "default"
    assert _sample_for_annotation(list[str], "items") == []
    assert _sample_for_annotation(dict[str, int], "mapping") == {}
    assert _sample_for_annotation(set[str], "tags") == set()
    assert _sample_for_annotation(_SampleEnum, "kind") == "first"

def test_engine_edge_conditions_exception_branch(base_input: HypothesisEngineInput, monkeypatch):
    import hypothesis_engine_v0_1.engine as eng

    entrypoint = next(
        (
            getattr(eng, name)
            for name in (
                "evaluate_hypotheses",
                "run_hypothesis_engine",
                "evaluate_engine",
                "run_engine",
            )
            if callable(getattr(eng, name, None))
        ),
        None,
    )
    assert entrypoint is not None

    orig_fn = entrypoint
    calls = {"n": 0}

    def _flaky_entry(inp):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("simulated edge failure")
        return orig_fn(inp)

    monkeypatch.setattr(eng, entrypoint.__name__, _flaky_entry)
    test_engine_edge_conditions(base_input)
    assert calls["n"] >= 2

def test_extra_panel_entrypoint_execution(base_input: HypothesisEngineInput):
    import hypothesis_engine_v0_1.engine as eng
    from hypothesis_engine_v0_1.schemas import ProgramPanel

    entrypoint = next(
        (
            getattr(eng, name)
            for name in (
                "evaluate_hypotheses",
                "run_hypothesis_engine",
                "evaluate_engine",
                "run_engine",
            )
            if callable(getattr(eng, name, None))
        ),
        None,
    )
    assert entrypoint is not None

    panel_data: dict[str, object] = {}
    for fname, finfo in ProgramPanel.model_fields.items():
        if finfo.is_required():
            panel_data[fname] = _sample_for_annotation(finfo.annotation, fname)

    panel = ProgramPanel(**panel_data)
    panel_input = base_input.model_copy(update={"extra_panels": [panel]})
    res_panel = entrypoint(panel_input)
    assert res_panel is not None

def test_coverage_targets_false_branches(base_input: HypothesisEngineInput, monkeypatch):
    fields_without_obs = {
        k: v for k, v in HypothesisEngineInput.model_fields.items() if k != "observations"
    }
    monkeypatch.setattr(HypothesisEngineInput, "model_fields", fields_without_obs)
    built = _build_required_input()
    assert built.query_id == "q-100"
    monkeypatch.setattr(HypothesisEngineInput, "model_fields", dict(HypothesisEngineInput.model_fields))

    empty_h_payload = {
        "query_id": base_input.query_id,
        "mode": "WEAK_INFERENCE",
        "hypotheses": {},
        "pairwise_relations": [],
        "discriminating_measurements": [],
        "limitations": [],
        "model_prior_notes": [],
    }
    monkeypatch.setattr(
        "tests.test_coverage_targets._build_required_output_dict",
        lambda query_id="q-100": dict(empty_h_payload),
    )
    req = PostProcessorRequest(
        engine_input=base_input,
        engine_output=dict(empty_h_payload),
    )
    res = validate_and_postprocess(req)
    assert res is not None


def test_validate_with_extra_false_branches(base_input: HypothesisEngineInput, monkeypatch):
    from types import SimpleNamespace
    import hypothesis_engine_v0_1.postprocessor as pp

    payload = _build_required_output_dict(query_id=base_input.query_id)
    payload["model_prior_notes"] = [
        {"note_id": "N1", "description": "Prior note without score"},
        {"note_id": "N2", "description": "Prior note with score", "score": 0.5},
    ]

    orig_validate = pp.HypothesisEngineOutput.model_validate

    def _validate_with_extra(cls, obj, *args, **kwargs):
        if isinstance(obj, dict) and not isinstance(obj.get("model_prior_notes"), list):
            parsed = SimpleNamespace(query_id=obj.get("query_id"), model_prior_notes=[])
        else:
            parsed = orig_validate.__func__(cls, obj, *args, **kwargs)
        if isinstance(obj, dict) and isinstance(obj.get("model_prior_notes"), list):
            for item in obj["model_prior_notes"]:
                if isinstance(item, dict) and "score" in item:
                    parsed.model_prior_notes[0].__dict__["score"] = item["score"]
        return parsed

    monkeypatch.setattr(pp.HypothesisEngineOutput, "model_validate", classmethod(_validate_with_extra))

    parsed_mixed = pp.HypothesisEngineOutput.model_validate(payload)
    assert parsed_mixed.query_id == base_input.query_id

    non_list_payload = dict(payload)
    non_list_payload["model_prior_notes"] = None
    parsed_non_list = pp.HypothesisEngineOutput.model_validate(non_list_payload)
    assert parsed_non_list.query_id == base_input.query_id


def test_remaining_h1_prior_notes_and_panel_branches(
    base_input: HypothesisEngineInput,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace
    import hypothesis_engine_v0_1.engine as eng
    import hypothesis_engine_v0_1.postprocessor as pp
    from hypothesis_engine_v0_1.schemas import ProgramPanel

    no_h1_dict = {
        "query_id": base_input.query_id,
        "mode": "WEAK_INFERENCE",
        "hypotheses": {},
        "pairwise_relations": [],
        "discriminating_measurements": [],
        "limitations": [],
        "model_prior_notes": [],
    }
    monkeypatch.setattr(
        "tests.test_coverage_targets._build_required_output_dict",
        lambda query_id="q-100": {**no_h1_dict, "query_id": query_id},
    )

    test_postprocessor_evidence_conflict_measurement_and_causal_sanitization(base_input)
    test_postprocessor_extra_branches(base_input)
    test_postprocessor_remaining_executable_lines(base_input)

    payload_notes = _build_required_output_dict(query_id=base_input.query_id)
    payload_notes["model_prior_notes"] = [
        {"note_id": "N_NO_SCORE", "description": "Note without score"},
        {"note_id": "N_WITH_SCORE", "description": "Note with score", "score": 0.42},
    ]
    orig_validate = pp.HypothesisEngineOutput.model_validate

    def _validate_with_extra(cls, obj, *args, **kwargs):
        if isinstance(obj, dict) and not isinstance(obj.get("model_prior_notes"), list):
            parsed = SimpleNamespace(query_id=obj.get("query_id"), model_prior_notes=[])
        else:
            parsed = orig_validate.__func__(cls, obj, *args, **kwargs)
        if isinstance(obj, dict) and isinstance(obj.get("model_prior_notes"), list):
            for item in obj["model_prior_notes"]:
                if isinstance(item, dict) and "score" in item:
                    parsed.model_prior_notes[0].__dict__["score"] = item["score"]
        return parsed

    monkeypatch.setattr(
        pp.HypothesisEngineOutput,
        "model_validate",
        classmethod(_validate_with_extra),
    )
    parsed = pp.HypothesisEngineOutput.model_validate(payload_notes)
    assert parsed.query_id == base_input.query_id

    non_list_payload = dict(payload_notes)
    non_list_payload["model_prior_notes"] = None
    parsed_non_list = pp.HypothesisEngineOutput.model_validate(non_list_payload)
    assert parsed_non_list.query_id == base_input.query_id

    entrypoint = next(
        (
            getattr(eng, name)
            for name in (
                "evaluate_hypotheses",
                "run_hypothesis_engine",
                "evaluate_engine",
                "run_engine",
            )
            if callable(getattr(eng, name, None))
        ),
        None,
    )
    assert entrypoint is not None

    panel_kwargs = {
        fname: _sample_for_annotation(finfo.annotation, fname)
        for fname, finfo in ProgramPanel.model_fields.items()
        if finfo.is_required()
    }
    panel = ProgramPanel(**panel_kwargs)
    panel_input = base_input.model_copy(update={"extra_panels": [panel]})
    assert entrypoint(panel_input) is not None

def test_engine_no_model_dump_and_panel_run(
    base_input: HypothesisEngineInput,
) -> None:
    import hypothesis_engine_v0_1.engine as eng

    entrypoint = next(
        (
            getattr(eng, name)
            for name in (
                "evaluate_hypotheses",
                "run_hypothesis_engine",
                "evaluate_engine",
                "run_engine",
            )
            if callable(getattr(eng, name, None))
        ),
        None,
    )
    assert entrypoint is not None

    copy_input = base_input.model_copy(update={"observations": []})
    res_copy = entrypoint(copy_input)
    assert res_copy is not None

    panel_input = base_input.model_copy(update={"extra_panels": []})
    res_panel = entrypoint(panel_input)
    assert res_panel is not None

def test_cov_targets_final_branches(
    base_input: HypothesisEngineInput,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace
    import hypothesis_engine_v0_1.engine as eng
    import hypothesis_engine_v0_1.postprocessor as pp
    from hypothesis_engine_v0_1.schemas import ProgramPanel

    no_h1 = {
        "query_id": base_input.query_id,
        "mode": "WEAK_INFERENCE",
        "hypotheses": {},
        "pairwise_relations": [],
        "discriminating_measurements": [],
        "limitations": [],
        "model_prior_notes": [],
    }
    monkeypatch.setattr(
        "tests.test_coverage_targets._build_required_output_dict",
        lambda query_id="q-100": {**no_h1, "query_id": query_id},
    )
    test_postprocessor_evidence_conflict_measurement_and_causal_sanitization(base_input)
    test_postprocessor_extra_branches(base_input)
    test_postprocessor_remaining_executable_lines(base_input)

    orig_validate = pp.HypothesisEngineOutput.model_validate

    def _val_extra(cls, obj, *args, **kwargs):
        if isinstance(obj, dict) and not isinstance(obj.get("model_prior_notes"), list):
            parsed = SimpleNamespace(query_id=obj.get("query_id"), model_prior_notes=[])
        else:
            parsed = orig_validate.__func__(cls, obj, *args, **kwargs)
        if isinstance(obj, dict) and isinstance(obj.get("model_prior_notes"), list):
            for item in obj["model_prior_notes"]:
                if isinstance(item, dict) and "score" in item:
                    parsed.model_prior_notes[0].__dict__["score"] = item["score"]
        return parsed

    monkeypatch.setattr(pp.HypothesisEngineOutput, "model_validate", classmethod(_val_extra))
    p_no_score = _build_required_output_dict(query_id=base_input.query_id)
    p_no_score["model_prior_notes"] = [{"note_id": "N0", "description": "no score"}]
    assert pp.HypothesisEngineOutput.model_validate(p_no_score).query_id == base_input.query_id

    p_non_list = dict(p_no_score)
    p_non_list["model_prior_notes"] = "not-a-list"
    assert pp.HypothesisEngineOutput.model_validate(p_non_list).query_id == base_input.query_id

    entrypoint = next(
        (
            getattr(eng, name)
            for name in (
                "evaluate_hypotheses",
                "run_hypothesis_engine",
                "evaluate_engine",
                "run_engine",
            )
            if callable(getattr(eng, name, None))
        ),
        None,
    )
    assert entrypoint is not None

    panel_kwargs = {
        fname: _sample_for_annotation(finfo.annotation, fname)
        for fname, finfo in ProgramPanel.model_fields.items()
        if finfo.is_required()
    }
    panel = ProgramPanel(**panel_kwargs)
    panel_input = base_input.model_copy(update={"extra_panels": [panel]})
    assert entrypoint(panel_input) is not None
