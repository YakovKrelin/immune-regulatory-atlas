from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from hypothesis_engine_v0_1.api import create_app


REPO_ROOT = Path(__file__).resolve().parents[1]
SUITE_YAML_PATH = REPO_ROOT / "tests" / "fixtures" / "bio_regression_suite.yaml"
REPLAY_SCHEMA_PATH = REPO_ROOT / "schemas" / "snapshot_replay.schema.json"

ALLOWED_AXIS_PREFIXES = {
    "INF_",
    "IFN_",
    "TNF_",
    "IL1_",
    "HYP_",
    "CMP_",
    "AP_",
    "REG_",
    "INHYP_",
    "INIFN_",
    "INTNIL1_",
    "HYPCMP_",
    "IFNAP_",
    "REGINF_",
    "REGTME_",
    "SYS_",
}


def _load_suite() -> dict[str, Any]:
    raw = yaml.safe_load(SUITE_YAML_PATH.read_text(encoding="utf-8"))
    assert isinstance(raw, dict), "Suite root must be a mapping"
    return raw


def _load_replay_schema() -> dict[str, Any]:
    schema = json.loads(REPLAY_SCHEMA_PATH.read_text(encoding="utf-8"))
    assert isinstance(schema, dict), "Snapshot replay schema must be a JSON object"
    return schema


def _validate_against_schema(instance: dict[str, Any], schema: dict[str, Any]) -> None:
    required = schema.get("required", [])
    for key in required:
        assert key in instance, f"Missing required field in snapshot manifest: {key}"

    if schema.get("additionalProperties") is False:
        allowed_keys = set(schema.get("properties", {}).keys())
        extra_keys = set(instance.keys()) - allowed_keys
        assert not extra_keys, f"Unexpected keys in snapshot manifest: {sorted(extra_keys)}"

    props = schema.get("properties", {})
    sha256_re = re.compile(r"^[a-f0-9]{64}$")

    for key, val in instance.items():
        spec = props.get(key, {})
        expected_type = spec.get("type")
        if expected_type == "string":
            assert isinstance(val, str), f"Field {key} must be a string"
            if "minLength" in spec:
                assert len(val) >= spec["minLength"], f"Field {key} shorter than minLength"
            if "pattern" in spec and spec["pattern"] == "^[a-f0-9]{64}$":
                assert sha256_re.match(val), f"Field {key} must be a lowercase 64-char SHA-256 hex string"
            if "enum" in spec:
                assert val in spec["enum"], f"Field {key} value {val!r} not in enum {spec['enum']}"
        elif expected_type == "boolean":
            assert isinstance(val, bool), f"Field {key} must be a boolean"
        elif expected_type == "array":
            assert isinstance(val, list), f"Field {key} must be a list"
            if spec.get("uniqueItems"):
                assert len(val) == len(set(val)), f"Field {key} must contain unique items"


def test_regression_suite_schema_and_uniqueness() -> None:
    suite = _load_suite()
    assert suite.get("schema_version") == "1.0"
    assert isinstance(suite.get("suite_name"), str) and suite["suite_name"]

    tolerances = suite.get("default_tolerances", {})
    assert tolerances.get("max_unsupported_claims", 0) >= 0
    assert tolerances.get("require_deterministic_replay") is True

    cases = suite.get("cases", [])
    assert isinstance(cases, list) and len(cases) >= 2

    seen_ids: set[str] = set()
    for case in cases:
        case_id = case["case_id"]
        assert case_id not in seen_ids, f"Duplicate case_id: {case_id}"
        seen_ids.add(case_id)

        prefix = case["axis_prefix"]
        assert prefix in ALLOWED_AXIS_PREFIXES, f"Unknown axis_prefix {prefix!r} in {case_id}"

        expected = case["expected"]
        assert isinstance(expected.get("allowed_inference_modes"), list)
        assert len(expected["allowed_inference_modes"]) >= 1
        assert isinstance(expected.get("must_abstain"), bool)
        assert isinstance(expected.get("forbidden_claims"), list)


def test_snapshot_replay_schema_validation_contract() -> None:
    schema = _load_replay_schema()
    sample_manifest = {
        "snapshot_id": "snap_2026_12_12_001",
        "created_at_utc": "2026-12-12T21:53:00Z",
        "corpus_freeze_hash": "a" * 64,
        "rules_bundle_hash": "b" * 64,
        "engine_version": "0.1.0",
        "input_hash": "c" * 64,
        "expected_output_hash": "d" * 64,
        "expected_inference_mode": "abstain",
        "expected_abstained": True,
        "expected_conflict_ids": ["CONF_001"],
    }
    _validate_against_schema(sample_manifest, schema)


@pytest.mark.parametrize(
    "case",
    _load_suite()["cases"],
    ids=lambda c: c["case_id"],
)
def test_biological_regression_case_execution(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: dict[str, Any]) -> None:
    db_file = tmp_path / "bio_reg.sqlite"
    monkeypatch.setenv("BIOOS_WORKSPACE_DB", str(db_file))

    app = create_app()
    with TestClient(app) as client:
        resp = client.post(
            "/v0.1/workspace/runs",
            json={
                "engine_input": case["engine_input"],
                "max_bullets_per_section": 5,
                "strict_postprocess": False,
            },
        )
        assert resp.status_code in (200, 201), f"Unexpected status {resp.status_code}: {resp.text}"
        body = resp.json()
        assert isinstance(body.get("run_id"), str) and body["run_id"]
        assert isinstance(body.get("input_hash"), str) and len(body["input_hash"]) == 64
        assert isinstance(body.get("output_hash"), str) and len(body["output_hash"]) == 64

        response_payload = body.get("response", {})
        rendered_text = json.dumps(response_payload, ensure_ascii=False).lower()
        for forbidden in case["expected"]["forbidden_claims"]:
            assert forbidden.lower() not in rendered_text, (
                f"Forbidden claim {forbidden!r} appeared in output for {case['case_id']}"
            )


def test_deterministic_snapshot_replay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    suite = _load_suite()
    sample_input = suite["cases"][0]["engine_input"]
    payload = {
        "engine_input": sample_input,
        "max_bullets_per_section": 5,
        "strict_postprocess": False,
    }

    db_a = tmp_path / "replay_a.sqlite"
    monkeypatch.setenv("BIOOS_WORKSPACE_DB", str(db_a))
    with TestClient(create_app()) as client_a:
        res_a = client_a.post("/v0.1/workspace/runs", json=payload)
        assert res_a.status_code in (200, 201)
        run_a = res_a.json()

    db_b = tmp_path / "replay_b.sqlite"
    monkeypatch.setenv("BIOOS_WORKSPACE_DB", str(db_b))
    with TestClient(create_app()) as client_b:
        res_b = client_b.post("/v0.1/workspace/runs", json=payload)
        assert res_b.status_code in (200, 201)
        run_b = res_b.json()

    assert run_a["input_hash"] == run_b["input_hash"]
    assert run_a["output_hash"] == run_b["output_hash"]
    assert run_a["rules_bundle_hash"] == run_b["rules_bundle_hash"]


def test_input_mutation_changes_input_hash(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "mutation.sqlite"
    monkeypatch.setenv("BIOOS_WORKSPACE_DB", str(db_file))

    base_input = {
        "query_id": "q_mut_base",
        "target": {"entity": "IL6", "axis": "inflammation_core_rules"},
        "context": {
            "organism": "Homo sapiens",
            "tissue": "peripheral_blood",
            "cell_type": "monocyte_macrophage",
            "condition": {"state": "baseline"},
        },
        "observations": [
            {
                "observation_id": "obs_il6_1",
                "entity": "IL6",
                "assay": "elisa",
                "measurement_level": "protein",
                "direction": "up",
            }
        ],
    }
    mutated_input = {
        "query_id": "q_mut_alt",
        "target": {"entity": "IL6", "axis": "inflammation_core_rules"},
        "context": {
            "organism": "Homo sapiens",
            "tissue": "peripheral_blood",
            "cell_type": "monocyte_macrophage",
            "condition": {"state": "baseline"},
        },
        "observations": [
            {
                "observation_id": "obs_il6_1",
                "entity": "IL6",
                "assay": "elisa",
                "measurement_level": "protein",
                "direction": "down",
            }
        ],
    }

    with TestClient(create_app()) as client:
        r1 = client.post("/v0.1/workspace/runs", json={"engine_input": base_input})
        r2 = client.post("/v0.1/workspace/runs", json={"engine_input": mutated_input})
        assert r1.status_code in (200, 201)
        assert r2.status_code in (200, 201)
        assert r1.json()["input_hash"] != r2.json()["input_hash"]