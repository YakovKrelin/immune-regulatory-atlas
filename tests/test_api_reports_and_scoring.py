from fastapi.testclient import TestClient
from hypothesis_engine_v0_1.api import create_app


def test_list_and_load_reports():
    client = TestClient(create_app())
    res = client.get("/v0.1/hypothesis-engine/reports")
    assert res.status_code == 200
    reports = res.json().get("reports", [])
    assert len(reports) >= 1

    first = reports[0]
    loaded = client.get("/v0.1/hypothesis-engine/reports/load", params={"path": first})
    assert loaded.status_code == 200
    assert isinstance(loaded.json(), dict)

    bad = client.get("/v0.1/hypothesis-engine/reports/load", params={"path": "../pyproject.toml"})
    assert bad.status_code == 400


def test_scoring_evaluate_endpoint():
    client = TestClient(create_app())

    empty_res = client.post(
        "/v0.1/hypothesis-engine/scoring/evaluate",
        json={"observations": [], "policy": None},
    )
    assert empty_res.status_code == 200
    assert empty_res.json()["net_score"] == 0.0

    support_res = client.post(
        "/v0.1/hypothesis-engine/scoring/evaluate",
        json={
            "observations": [
                {
                    "observation_id": "obs-1",
                    "source_type": "literature",
                    "direction": "support",
                    "confidence": 0.8,
                }
            ],
            "policy": None,
        },
    )
    assert support_res.status_code == 200
    assert support_res.json()["passed_threshold"] is True

    conflict_res = client.post(
        "/v0.1/hypothesis-engine/scoring/evaluate",
        json={
            "observations": [
                {
                    "observation_id": "obs-1",
                    "source_type": "literature",
                    "direction": "support",
                    "confidence": 0.8,
                },
                {
                    "observation_id": "obs-2",
                    "source_type": "literature",
                    "direction": "contradict",
                    "confidence": 0.6,
                },
            ],
            "policy": None,
        },
    )
    assert conflict_res.status_code == 200
    body = conflict_res.json()
    assert body["conflict_penalty"] > 0.0
    assert body["passed_threshold"] is False

    invalid_res = client.post(
        "/v0.1/hypothesis-engine/scoring/evaluate",
        json={"observations": [{"observation_id": "bad"}]},
    )
    assert invalid_res.status_code == 422
