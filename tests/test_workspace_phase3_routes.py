from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from bioos.workspace_router import get_workspace_store, router as workspace_router
from bioos.workspace_store import WorkspaceStore


@pytest.fixture()
def client_and_run(tmp_path: Path):
    db_file = tmp_path / "phase3_workspace_test.sqlite3"
    store = WorkspaceStore(db_path=db_file)

    ctx = store.create_context("treg_suppression", {"tissue": "tumor_microenvironment"})
    run = store.create_run(
        context_id=ctx["context_id"],
        upload_id=None,
        input_hash="a" * 64,
        output_hash="b" * 64,
        explanation_hash="c" * 64,
        rules_bundle_hash="d" * 64,
        request_payload={"targets": ["FOXP3", "IL10"]},
        response_payload={"status": "ok"},
    )

    app = FastAPI()
    app.dependency_overrides[get_workspace_store] = lambda: store
    app.include_router(workspace_router)

    client = TestClient(app)
    return client, store, ctx["context_id"], run["run_id"]


def test_experiment_plans_create_list_and_404(client_and_run):
    client, _store, ctx_id, run_id = client_and_run

    resp = client.post(
        f"/v0.1/workspace/runs/{run_id}/experiment-plans",
        json={
            "run_id": run_id,
            "context_id": ctx_id,
            "strategy": "perturbation_sweep",
            "parameters": {"knockout": ["FOXP3"]},
        },
    )
    assert resp.status_code == 201, resp.text
    plan = resp.json()["plan"]
    assert plan["run_id"] == run_id
    assert len(plan["plan_sha256"]) == 64

    listed = client.get(f"/v0.1/workspace/runs/{run_id}/experiment-plans")
    assert listed.status_code == 200
    assert listed.json()["count"] == 1

    missing = client.get("/v0.1/workspace/runs/run_missing/experiment-plans")
    assert missing.status_code == 404


def test_uncertainty_sweeps_create_list_and_fail_closed_422(client_and_run):
    client, store, _ctx_id, run_id = client_and_run

    resp = client.post(
        f"/v0.1/workspace/runs/{run_id}/uncertainty-sweeps",
        json={
            "run_id": run_id,
            "mode": "threshold_sensitivity",
            "snapshot_sha256": "e" * 64,
            "perturbations": {"delta": 0.1},
        },
    )
    assert resp.status_code == 201, resp.text
    sweep = resp.json()["sweep"]
    assert sweep["rules_bundle_hash"] == "d" * 64
    assert sweep["summary"]["abstained"] is False

    listed = client.get(f"/v0.1/workspace/runs/{run_id}/uncertainty-sweeps")
    assert listed.status_code == 200
    assert listed.json()["count"] == 1

    run_no_rules = store.create_run(
        context_id=None,
        upload_id=None,
        input_hash="1" * 64,
        output_hash="2" * 64,
        explanation_hash="3" * 64,
        rules_bundle_hash="",
        request_payload={},
        response_payload={},
    )
    bad = client.post(
        f"/v0.1/workspace/runs/{run_no_rules['run_id']}/uncertainty-sweeps",
        json={"run_id": run_no_rules["run_id"], "mode": "threshold_sensitivity"},
    )
    assert bad.status_code == 422


def test_report_exports_create_get_and_404(client_and_run):
    client, _store, _ctx_id, run_id = client_and_run

    resp = client.post(
        f"/v0.1/workspace/runs/{run_id}/exports",
        json={
            "run_id": run_id,
            "format": "json",
            "snapshot_sha256": "f" * 64,
            "artifact_path": "artifacts/report_001.json",
        },
    )
    assert resp.status_code == 201, resp.text
    exp = resp.json()["export"]
    assert len(exp["content_sha256"]) == 64
    assert exp["manifest"]["rules_bundle_hash"] == "d" * 64

    fetched = client.get(f"/v0.1/workspace/exports/{exp['export_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["export"]["export_id"] == exp["export_id"]

    missing = client.get("/v0.1/workspace/exports/exp_missing")
    assert missing.status_code == 404