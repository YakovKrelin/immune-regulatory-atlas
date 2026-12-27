from __future__ import annotations

import json
from pathlib import Path
import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from bioos.workspace_router import get_workspace_store
from bioos.workspace_store import WorkspaceStore
from hypothesis_engine_v0_1.api import create_app


def _sample_engine_input() -> dict:
    sample_path = Path(__file__).resolve().parent.parent / "hypothesis_engine_v0_1" / "sample_input.json"
    if sample_path.exists():
        return json.loads(sample_path.read_text(encoding="utf-8-sig"))
    return {
        "context": {
            "organism": "Homo sapiens",
            "tissue": "blood",
            "cell_type": "T_cell",
            "condition": "baseline",
        },
        "observations": [],
    }


def test_workspace_sqlite_crud_run_and_annotations(tmp_path: Path) -> None:
    store = WorkspaceStore(db_path=tmp_path / "test_workspace.sqlite3")
    app = create_app()
    app.dependency_overrides[get_workspace_store] = lambda: store
    client = TestClient(app)

    health_resp = client.get("/v0.1/workspace/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"

    ctx_resp = client.post(
        "/v0.1/workspace/contexts",
        json={"name": "Workspace Context", "payload": {"organism": "Homo sapiens", "oxygen": "normoxia"}},
    )
    assert ctx_resp.status_code == 201
    context_id = ctx_resp.json()["context_id"]

    upl_resp = client.post(
        "/v0.1/workspace/uploads",
        json={
            "filename": "axis_batch.json",
            "records": [{"axis": "IL6_JAK_STAT3", "value": 1.4}],
            "metadata": {"source": "unit_test"},
        },
    )
    assert upl_resp.status_code == 201
    upload_id = upl_resp.json()["upload_id"]
    assert upl_resp.json()["row_count"] == 1
    assert len(upl_resp.json()["content_sha256"]) == 64

    engine_input = _sample_engine_input()
    run_resp = client.post(
        "/v0.1/workspace/runs",
        json={
            "engine_input": engine_input,
            "context_id": context_id,
            "upload_id": upload_id,
            "max_bullets_per_section": 5,
            "strict_postprocess": False,
        },
    )
    assert run_resp.status_code == 201
    run_data = run_resp.json()
    run_id = run_data["run_id"]
    assert len(run_data["input_hash"]) == 64
    assert len(run_data["output_hash"]) == 64

    fetched_run = client.get(f"/v0.1/workspace/runs/{run_id}")
    assert fetched_run.status_code == 200
    assert fetched_run.json()["run_id"] == run_id

    ann_resp = client.post(
        "/v0.1/workspace/annotations",
        json={
            "run_id": run_id,
            "target_key": "axis_01",
            "note": "Verified baseline signal in SQLite test",
            "status_tag": "reviewed",
        },
    )
    assert ann_resp.status_code == 201
    assert ann_resp.json()["run_id"] == run_id

    anns_list = client.get("/v0.1/workspace/annotations", params={"run_id": run_id})
    assert anns_list.status_code == 200
    assert len(anns_list.json()["annotations"]) == 1