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
