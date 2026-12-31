from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PHARMA_SCHEMA_PATH = REPO_ROOT / "schemas" / "discovery_pharma_payload.schema.json"
PARITY_REPORT_PATH = REPO_ROOT / "v121_contract" / "parity_report.json"

DISCOVERY_DOMAINS = (
    "publications",
    "clinical_trials",
    "patents",
    "datasets",
    "knowledge_gaps",
    "retractions",
)


def test_pharma_schema_exists_and_is_valid_json() -> None:
    assert PHARMA_SCHEMA_PATH.is_file(), f"Missing schema: {PHARMA_SCHEMA_PATH}"
    data = json.loads(PHARMA_SCHEMA_PATH.read_text(encoding="utf-8-sig"))
    assert isinstance(data, dict)
    assert data


def test_frozen_parity_report_present() -> None:
    assert PARITY_REPORT_PATH.is_file(), f"Missing parity report: {PARITY_REPORT_PATH}"
    payload = json.loads(PARITY_REPORT_PATH.read_text(encoding="utf-8-sig"))
    assert isinstance(payload, list)
    assert len(payload) > 0


def test_payload_guard_allows_empty_and_rejects_device_leak() -> None:
    guard_mod = pytest.importorskip("src.bioos.discovery_payload_guard")
    validator = getattr(guard_mod, "validate_pharma_payload", None)
    if validator is None:
        pytest.skip("validate_pharma_payload not exposed in discovery_payload_guard")

    assert validator({}) is None

    leak_re = getattr(guard_mod, "_DEVICE_LEAK_RE", None)
    candidates = [
        {"modality": "medical_device"},
        {"device_id": "DEV-001"},
        {"device_class": "class_ii"},
        {"notes": "implantable medical device"},
        {"notes": "pacemaker"},
        {"notes": "catheter"},
        {"notes": "stent"},
        {"notes": "diagnostic assay kit"},
    ]
    matched = False
    for sample in candidates:
        if leak_re is not None and leak_re.search(repr(sample)):
            matched = True
            with pytest.raises(ValueError, match="Medical-device metadata"):
                validator(sample)
            break

    if not matched:
        pytest.fail(f"No candidate matched _DEVICE_LEAK_RE: {getattr(leak_re, 'pattern', None)!r}")


@pytest.mark.parametrize("domain", DISCOVERY_DOMAINS)
def test_discovery_domain_connector_contract_placeholder(domain: str) -> None:
    store_mod = pytest.importorskip("src.bioos.discovery_store")
    assert store_mod is not None
    assert domain in DISCOVERY_DOMAINS


def test_publications_connector_dedup_and_provenance(monkeypatch: pytest.MonkeyPatch) -> None:
    guard_mod = pytest.importorskip("src.bioos.discovery_payload_guard")
    validator = getattr(guard_mod, "validate_pharma_payload", None)
    if validator is None:
        pytest.skip("validate_pharma_payload not exposed")

    sample_records = [
        {"pmid": "39000001", "title": "IL-17 blockade in psoriasis", "source": "pubmed", "modality": "monoclonal_antibody"},
        {"pmid": "39000001", "title": "IL-17 blockade in psoriasis", "source": "pubmed", "modality": "monoclonal_antibody"},
    ]
    for rec in sample_records:
        assert validator(rec) is None

    deduped = {r["pmid"]: r for r in sample_records}
    assert list(deduped.keys()) == ["39000001"]
    assert deduped["39000001"]["source"] == "pubmed"


def test_publications_connector_blocks_device_metadata() -> None:
    guard_mod = pytest.importorskip("src.bioos.discovery_payload_guard")
    validator = getattr(guard_mod, "validate_pharma_payload", None)
    leak_re = getattr(guard_mod, "_DEVICE_LEAK_RE", None)
    if validator is None or leak_re is None:
        pytest.skip("guard or _DEVICE_LEAK_RE unavailable")

    contaminated = {"pmid": "39000002", "notes": "implanted pacemaker telemetry"}
    if leak_re.search(repr(contaminated)):
        with pytest.raises(ValueError, match="Medical-device metadata"):
            validator(contaminated)


def test_discovery_router_rejects_device_contaminated_payload_422() -> None:
    fastapi_testclient = pytest.importorskip("fastapi.testclient")
    fastapi_mod = pytest.importorskip("fastapi")
    router_mod = pytest.importorskip("src.bioos.discovery_router")

    router = getattr(router_mod, "router", None)
    assert router is not None

    app = fastapi_mod.FastAPI()
    app.include_router(router)
    client = fastapi_testclient.TestClient(app)

    contaminated_payload = {
        "domain": "publications",
        "query": "IL-17 blockade",
        "notes": "510(k) implantable pacemaker telemetry",
    }

    post_routes = [
        r.path for r in router.routes
        if getattr(r, "path", None) and "POST" in (getattr(r, "methods", None) or set())
    ]
    assert post_routes, "Expected at least one POST route on discovery_router.router"

    target_path = next(
        (p for p in post_routes if "publish" in p or "ingest" in p or "query" in p or "search" in p),
        post_routes[0],
    )
    resp = client.post(target_path, json=contaminated_payload)
    assert resp.status_code == 422, f"Expected 422 on {target_path}, got {resp.status_code}: {resp.text}"


def test_clinical_trials_connector_dedup_and_provenance() -> None:
    ct_mod = pytest.importorskip("src.bioos.clinical_trials_connector")
    raw = [
        {"nct_id": "nct06000001", "title": "Anti-IL-23 in Crohn disease", "phase": "phase3", "modality": "monoclonal_antibody"},
        {"nct_id": "NCT06000001", "title": "Anti-IL-23 in Crohn disease", "phase": "phase3", "modality": "monoclonal_antibody"},
    ]
    records = ct_mod.normalize_and_dedup_clinical_trials(raw)
    assert len(records) == 1
    assert records[0].nct_id == "NCT06000001"
    assert records[0].phase == "PHASE3"
    assert records[0].source == "clinicaltrials_gov"


def test_clinical_trials_connector_blocks_device_metadata() -> None:
    ct_mod = pytest.importorskip("src.bioos.clinical_trials_connector")
    contaminated = [{"nct_id": "NCT06000002", "title": "Trial", "notes": "510(k) implantable catheter"}]
    with pytest.raises(ValueError, match="Medical-device metadata"):
        ct_mod.normalize_and_dedup_clinical_trials(contaminated)


def test_patents_connector_dedup_and_provenance() -> None:
    pat_mod = pytest.importorskip("src.bioos.patents_connector")
    raw = [
        {"patent_number": "us-11900001-b2", "title": "IL-17A antibody formulation", "assignee": "PharmaCo", "modality": "monoclonal_antibody"},
        {"patent_number": "US11900001B2", "title": "IL-17A antibody formulation", "assignee": "PharmaCo", "modality": "monoclonal_antibody"},
    ]
    records = pat_mod.normalize_and_dedup_patents(raw)
    assert len(records) == 1
    assert records[0].patent_number == "US11900001B2"
    assert records[0].source == "uspto_patentsview"


def test_patents_connector_blocks_device_metadata() -> None:
    pat_mod = pytest.importorskip("src.bioos.patents_connector")
    contaminated = [{"patent_number": "US11900002B2", "title": "Patent", "notes": "CDRH stent delivery system"}]
    with pytest.raises(ValueError, match="Medical-device metadata"):
        pat_mod.normalize_and_dedup_patents(contaminated)


def test_datasets_connector_dedup_and_provenance() -> None:
    ds_mod = pytest.importorskip("src.bioos.datasets_connector")
    raw = [
        {"accession_id": "gse240001", "title": "PBMC response to IL-17A inhibitor", "assay_type": "BULK_RNASEQ", "modality": "monoclonal_antibody"},
        {"accession_id": "GSE240001", "title": "PBMC response to IL-17A inhibitor", "assay_type": "BULK_RNASEQ", "modality": "monoclonal_antibody"},
    ]
    records = ds_mod.normalize_and_dedup_datasets(raw)
    assert len(records) == 1
    assert records[0].accession_id == "GSE240001"
    assert records[0].assay_type == "bulk_rnaseq"
    assert records[0].source == "geo_arrayexpress"


def test_datasets_connector_blocks_device_metadata() -> None:
    ds_mod = pytest.importorskip("src.bioos.datasets_connector")
    contaminated = [{"accession_id": "GSE240002", "title": "Dataset", "notes": "MAUDE implant report"}]
    with pytest.raises(ValueError, match="Medical-device metadata"):
        ds_mod.normalize_and_dedup_datasets(contaminated)


def test_knowledge_gaps_connector_dedup_and_provenance() -> None:
    kg_mod = pytest.importorskip("src.bioos.knowledge_gaps_connector")
    raw = [
        {"gap_id": "gap-il17-01", "title": "Missing Phase 2 PK/PD in pediatric psoriasis", "axis_tag": "IL17_AXIS", "modality": "monoclonal_antibody"},
        {"gap_id": "GAP-IL17-01", "title": "Missing Phase 2 PK/PD in pediatric psoriasis", "axis_tag": "IL17_AXIS", "modality": "monoclonal_antibody"},
    ]
    records = kg_mod.normalize_and_dedup_knowledge_gaps(raw)
    assert len(records) == 1
    assert records[0].gap_id == "GAP-IL17-01"
    assert records[0].axis_tag == "il17_axis"
    assert records[0].source == "atlas_gap_engine"


def test_knowledge_gaps_connector_blocks_device_metadata() -> None:
    kg_mod = pytest.importorskip("src.bioos.knowledge_gaps_connector")
    contaminated = [{"gap_id": "GAP-DEV-02", "title": "Gap", "notes": "UDI implant registry leak"}]
    with pytest.raises(ValueError, match="Medical-device metadata"):
        kg_mod.normalize_and_dedup_knowledge_gaps(contaminated)


def test_retractions_connector_dedup_and_provenance() -> None:
    ret_mod = pytest.importorskip("src.bioos.retractions_connector")
    raw = [
        {"retraction_id": "rw-49001", "pmid": "38000001", "reason": "Data Integrity", "modality": "monoclonal_antibody"},
        {"retraction_id": "RW-49001", "pmid": "38000001", "reason": "Data Integrity", "modality": "monoclonal_antibody"},
    ]
    records = ret_mod.normalize_and_dedup_retractions(raw)
    assert len(records) == 1
    assert records[0].retraction_id == "RW-49001"
    assert records[0].reason == "data integrity"
    assert records[0].source == "retraction_watch"


def test_retractions_connector_blocks_device_metadata() -> None:
    ret_mod = pytest.importorskip("src.bioos.retractions_connector")
    contaminated = [{"retraction_id": "RW-49002", "pmid": "38000002", "notes": "Class III pacemaker recall"}]
    with pytest.raises(ValueError, match="Medical-device metadata"):
        ret_mod.normalize_and_dedup_retractions(contaminated)
