"""Phase 5 Discovery Layer route, store, and connector tests (Day 119)."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.bioos import discovery_router
from src.bioos.discovery_connectors import (
    ClinicalTrialsConnector,
    DatasetsConnector,
    KnowledgeGapsConnector,
    PatentsConnector,
    PublicationsConnector,
    RetractionsConnector,
)
from src.bioos.discovery_store import DiscoveryStore


def test_discovery_store_upsert_and_domain_validation(tmp_path) -> None:
    store = DiscoveryStore(tmp_path / "discovery.sqlite3")
    saved = store.upsert_record(
        {
            "record_id": "pub-test-1",
            "domain": "publications",
            "provider": "PubMed",
            "title": "Test cytokine record",
            "external_id": "PMID:99999999",
            "axis_tags": ["inflammation"],
            "has_perturbation": False,
            "retraction_status": "none",
            "payload": {"year": 2026},
        }
    )
    assert saved["record_id"] == "pub-test-1"
    assert store.get_record("pub-test-1")["external_id"] == "PMID:99999999"
    assert len(store.list_records(domain="publications")) == 1
    assert store.list_records(domain="patents") == []

    with pytest.raises(ValueError, match="Unsupported discovery domain"):
        store.upsert_record(
            {
                "record_id": "bad-1",
                "domain": "invalid_domain",
                "provider": "PubMed",
                "title": "Bad",
                "external_id": "X1",
            }
        )


def test_phase5_connectors_deterministic_fixtures() -> None:
    pubs = PublicationsConnector().search(provider="PubMed")
    assert len(pubs) == 1 and pubs[0]["external_id"] == "PMID:39011201"

    trials = ClinicalTrialsConnector().search(query="hypoxia")
    assert len(trials) == 1 and trials[0]["external_id"] == "NCT06411820"

    patents = PatentsConnector().search(provider="EPO")
    assert len(patents) == 1 and patents[0]["external_id"] == "EP4491022A1"

    datasets = DatasetsConnector().search(provider="GEO")
    assert len(datasets) == 1 and datasets[0]["external_id"] == "GSE281402"

    gaps = KnowledgeGapsConnector().list_gaps(min_priority=0.75)
    assert len(gaps) == 1 and gaps[0]["axis_id"] == "hypoxia_cell_composition_integration"

    alerts = RetractionsConnector().list_alerts(status="retraction")
    assert len(alerts) == 1 and alerts[0]["severity"] == "critical"


def test_discovery_router_health_and_records_lifecycle(tmp_path, monkeypatch) -> None:
    test_store = DiscoveryStore(tmp_path / "router_discovery.sqlite3")
    monkeypatch.setattr(discovery_router, "get_store", lambda db_path=None: test_store)

    app = FastAPI()
    app.include_router(discovery_router.router)

    with TestClient(app) as client:
        health = client.get("/api/discovery/health")
        assert health.status_code == 200
        assert health.json()["phase"] == "phase5"

        bad_list = client.get("/api/discovery/records", params={"domain": "nope"})
        assert bad_list.status_code == 400

        post_resp = client.post(
            "/api/discovery/records",
            json={
                "record_id": "ds-test-1",
                "domain": "datasets",
                "provider": "GEO",
                "title": "GSE281402 fixture",
                "external_id": "GSE281402",
                "axis_tags": ["hypoxia"],
                "has_perturbation": True,
            },
        )
        assert post_resp.status_code == 200
        assert post_resp.json()["record"]["record_id"] == "ds-test-1"

        list_resp = client.get("/api/discovery/records", params={"domain": "datasets"})
        assert list_resp.status_code == 200
        assert list_resp.json()["count"] == 1

def test_discovery_pharma_payload_guard_accepts_and_rejects_device_leaks() -> None:
    from src.bioos.discovery_payload_guard import validate_pharma_payload
    from src.bioos.discovery_router import DiscoveryRecordIn

    valid_record = DiscoveryRecordIn(
        record_id="disc-pharma-001",
        domain="clinical_trials",
        provider="clinicaltrials_gov",
        title="Phase 2 IL-17A inhibitor trial",
        external_id="NCT05551234",
        axis_tags=["cytokine_signaling"],
        payload={
            "scope": "pharmaceutical_regulatory",
            "modality": "biologic",
            "identifiers": {
                "nct_id": "NCT05551234",
                "inn": "secukinumab",
                "atc_codes": ["L04AC10"],
            },
            "regulatory": {
                "applications": [
                    {
                        "agency": "FDA",
                        "application_type": "BLA",
                        "application_number": "125504",
                        "status": "approved",
                    }
                ]
            },
            "exclusions": {"device_scope_excluded": True},
        },
    )
    validate_pharma_payload(valid_record.payload)

    for leaked_term in ("510(k) K241234", "MAUDE event report 998877"):
        leaked_record = DiscoveryRecordIn(
            record_id="disc-device-leak",
            domain="patents",
            provider="uspto",
            title="Excluded device record",
            external_id="US-TEST-001",
            payload={"scope": "pharmaceutical_regulatory", "note": leaked_term},
        )
        try:
            validate_pharma_payload(leaked_record.payload)
        except ValueError as exc:
            assert "excluded" in str(exc).lower()
        else:
            raise AssertionError(f"Expected ValueError for leaked term: {leaked_term}")

def test_post_discovery_records_rejects_510k_payload_with_422(monkeypatch, tmp_path) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.bioos import discovery_router

    db_file = tmp_path / "discovery_phase5_test.sqlite3"
    monkeypatch.setattr(discovery_router, "DEFAULT_DB_PATH", db_file)

    app = FastAPI()
    app.include_router(discovery_router.router)
    client = TestClient(app)

    response = client.post(
        "/api/discovery/records",
        json={
            "record_id": "disc-device-510k-001",
            "domain": "patents",
            "provider": "uspto",
            "title": "Rejected 510(k) clearance submission",
            "external_id": "K241234",
            "axis_tags": ["regulatory_scope"],
            "payload": {
                "scope": "pharmaceutical_regulatory",
                "note": "510(k) Premarket Notification K241234",
            },
        },
    )

    assert response.status_code == 422
    assert "excluded" in response.json()["detail"].lower()