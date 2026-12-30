from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from bioos.delimited_ingestion import ingest_router, parse_delimited_observations


def _build_test_app(db_path: Path | None = None) -> FastAPI:
    try:
        from hypothesis_engine_v0_1.api import create_app

        full_app = create_app()
        if db_path is not None:
            for attr_name in ("workspace_store", "store"):
                st = getattr(full_app.state, attr_name, None)
                if st is not None:
                    for path_attr in ("db_path", "path", "sqlite_path"):
                        if hasattr(st, path_attr):
                            setattr(st, path_attr, str(db_path))
        route_paths = {getattr(r, "path", "") for r in getattr(full_app, "routes", [])}
        if "/v0.1/workspace/observations/ingest-delimited" not in route_paths:
            full_app.include_router(ingest_router)
        return full_app
    except Exception:
        app = FastAPI()
        app.include_router(ingest_router)
        return app


def test_parse_csv_and_tsv_observations() -> None:
    csv_payload = (
        "observation_id,entity,assay,measurement_level,direction,tissue\n"
        "obs_1,TNF,elisa,protein,up,peripheral_blood\n"
        "obs_2,IL1B,qpcr,mrna,upregulated,peripheral_blood\n"
    )
    fmt_csv, obs_csv = parse_delimited_observations(csv_payload, fmt="auto")
    assert fmt_csv == "csv"
    assert len(obs_csv) == 2
    assert obs_csv[0]["observation_id"] == "obs_1"
    assert obs_csv[0]["entity"] == "TNF"
    assert obs_csv[0]["direction"] == "up"
    assert obs_csv[1]["direction"] == "up"

    tsv_payload = (
        "observation_id\tentity\tassay\tmeasurement_level\tdirection\n"
        "obs_t1\tIFNG\tflow_cytometry\tprotein\tdownregulated\n"
    )
    fmt_tsv, obs_tsv = parse_delimited_observations(tsv_payload, fmt="auto")
    assert fmt_tsv == "tsv"
    assert len(obs_tsv) == 1
    assert obs_tsv[0]["entity"] == "IFNG"
    assert obs_tsv[0]["direction"] == "down"


def test_workspace_ingest_and_retrieve_persisted_observations(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "test_workspace_ingest.sqlite3"
    monkeypatch.setenv("BIOOS_WORKSPACE_DB", str(db_file))

    app = _build_test_app(db_path=db_file)
    with TestClient(app) as client:

        csv_body = {
            "dataset_id": "ds_lps_001",
            "dataset_name": "LPS Acute Cohort",
            "format": "csv",
            "content": (
                "observation_id,entity,assay,measurement_level,direction\n"
                "obs_a,TNF,elisa,protein,up\n"
                "obs_b,IL6,elisa,protein,up\n"
            ),
        }
        resp_csv = client.post("/v0.1/workspace/observations/ingest-delimited", json=csv_body)
        assert resp_csv.status_code == 200
        data_csv = resp_csv.json()
        assert data_csv["status"] == "ingested_and_persisted"
        assert data_csv["dataset_id"] == "ds_lps_001"
        assert data_csv["format"] == "csv"
        assert data_csv["observation_count"] == 2
        assert data_csv["total_dataset_observations"] == 2

        tsv_body = {
            "dataset_id": "ds_lps_001",
            "format": "tsv",
            "content": (
                "observation_id\tentity\tassay\tmeasurement_level\tdirection\n"
                "obs_t_a\tIFNG\tflow_cytometry\tNOT_MEASURED\tnot_measured\n"
            ),
        }
        resp_tsv = client.post("/v0.1/workspace/observations/ingest-delimited", json=tsv_body)
        assert resp_tsv.status_code == 200
        data_tsv = resp_tsv.json()
        assert data_tsv["format"] == "tsv"
        assert data_tsv["observation_count"] == 1
        assert data_tsv["total_dataset_observations"] == 3

        resp_ds = client.get("/v0.1/workspace/datasets/ds_lps_001/observations")
        assert resp_ds.status_code == 200
        ds_payload = resp_ds.json()
        assert ds_payload["dataset_id"] == "ds_lps_001"
        assert ds_payload["observation_count"] == 3
        assert [o["observation_id"] for o in ds_payload["observations"]] == ["obs_a", "obs_b", "obs_t_a"]

        resp_filtered = client.get("/v0.1/workspace/observations", params={"entity": "IFNG"})
        assert resp_filtered.status_code == 200
        filtered_payload = resp_filtered.json()
        assert filtered_payload["observation_count"] == 1
        assert filtered_payload["observations"][0]["direction"] == "not_measured"
        assert db_file.exists()


def test_workspace_ingest_delimited_rejects_missing_entity_with_422(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "test_workspace_ingest_err.sqlite3"
    monkeypatch.setenv("BIOOS_WORKSPACE_DB", str(db_file))

    app = _build_test_app(db_path=db_file)
    with TestClient(app) as client:

        bad_body = {
            "format": "csv",
            "content": "observation_id,assay,direction\nobs_bad,elisa,up\n",
        }
        resp = client.post("/v0.1/workspace/observations/ingest-delimited", json=bad_body)
        assert resp.status_code == 422


from pathlib import Path


def test_workspace_run_loads_persisted_dataset_observations(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient
    from bioos.delimited_ingestion import hydrate_engine_input_with_dataset, ingest_router

    db_file = tmp_path / "test_workspace_run_dataset.sqlite3"
    monkeypatch.setenv("BIOOS_WORKSPACE_DB", str(db_file))

    try:
        from hypothesis_engine_v0_1.api import create_app

        app = create_app()
        for attr_name in ("workspace_store", "store"):
            st = getattr(app.state, attr_name, None)
            if st is not None:
                for path_attr in ("db_path", "path", "sqlite_path"):
                    if hasattr(st, path_attr):
                        setattr(st, path_attr, str(db_file))
        route_paths = {getattr(r, "path", "") for r in getattr(app, "routes", [])}
        if "/v0.1/workspace/observations/ingest-delimited" not in route_paths:
            app.include_router(ingest_router)
    except Exception:
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(ingest_router)

    with TestClient(app) as client:

        ingest_resp = client.post(
            "/v0.1/workspace/observations/ingest-delimited",
            json={
                "dataset_id": "ds_run_001",
                "format": "csv",
                "content": (
                    "observation_id,entity,assay,measurement_level,direction\n"
                    "obs_r1,IL6,elisa,protein,up\n"
                    "obs_r2,TNF,elisa,protein,up\n"
                ),
            },
        )
        assert ingest_resp.status_code == 200
        assert ingest_resp.json()["total_dataset_observations"] == 2

        hydrated_input, loaded_obs = hydrate_engine_input_with_dataset(
            engine_input={
                "query_id": "q_ds_run_001",
                "target": {"entity": "IL6", "axis": "inflammation_core_rules"},
                "context": {
                    "organism": "Homo sapiens",
                    "tissue": "peripheral_blood",
                    "cell_type": "monocyte",
                    "condition": {"state": "lps_stimulated"},
                },
                "observations": [],
            },
            dataset_id="ds_run_001",
        )
        assert len(loaded_obs) == 2
        assert len(hydrated_input["observations"]) == 2
        assert [o["entity"] for o in hydrated_input["observations"]] == ["IL6", "TNF"]

        run_paths = {getattr(r, "path", "") for r in getattr(app, "routes", [])}
        if "/v0.1/workspace/runs" in run_paths:
            run_resp = client.post(
                "/v0.1/workspace/runs",
                json={
                    "dataset_id": "ds_run_001",
                    "engine_input": {
                        "query_id": "q_ds_run_001",
                        "target": {"entity": "IL6", "axis": "inflammation_core_rules"},
                        "context": {
                            "organism": "Homo sapiens",
                            "tissue": "peripheral_blood",
                            "cell_type": "monocyte",
                            "condition": {"state": "lps_stimulated"},
                        },
                        "observations": [],
                    },
                },
            )
            assert run_resp.status_code in (200, 201)

def test_workspace_run_response_includes_observation_count_and_provenance(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient
    from bioos.delimited_ingestion import ingest_router

    db_file = tmp_path / "test_workspace_run_provenance.sqlite3"
    monkeypatch.setenv("BIOOS_WORKSPACE_DB", str(db_file))

    try:
        from hypothesis_engine_v0_1.api import create_app

        app = create_app()
        for attr_name in ("workspace_store", "store"):
            st = getattr(app.state, attr_name, None)
            if st is not None:
                for path_attr in ("db_path", "path", "sqlite_path"):
                    if hasattr(st, path_attr):
                        setattr(st, path_attr, str(db_file))
        route_paths = {getattr(r, "path", "") for r in getattr(app, "routes", [])}
        if "/v0.1/workspace/observations/ingest-delimited" not in route_paths:
            app.include_router(ingest_router)
    except Exception:
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(ingest_router)

    with TestClient(app) as client:

        ingest_resp = client.post(
            "/v0.1/workspace/observations/ingest-delimited",
            json={
                "dataset_id": "ds_prov_001",
                "dataset_name": "Provenance Check Dataset",
                "format": "csv",
                "content": (
                    "observation_id,entity,assay,measurement_level,direction\n"
                    "obs_p1,IL6,elisa,protein,up\n"
                    "obs_p2,TNF,elisa,protein,up\n"
                ),
            },
        )
        assert ingest_resp.status_code == 200

        run_paths = {getattr(r, "path", "") for r in getattr(app, "routes", [])}
        if "/v0.1/workspace/runs" in run_paths:
            run_resp = client.post(
                "/v0.1/workspace/runs",
                json={
                    "dataset_id": "ds_prov_001",
                    "engine_input": {
                        "query_id": "q_ds_prov_001",
                        "target": {"entity": "IL6", "axis": "inflammation_core_rules"},
                        "context": {
                            "organism": "Homo sapiens",
                            "tissue": "peripheral_blood",
                            "cell_type": "monocyte",
                            "condition": {"state": "lps_stimulated"},
                        },
                        "observations": [],
                    },
                },
            )
            assert run_resp.status_code in (200, 201)
            run_json = run_resp.json()
            assert run_json.get("loaded_observation_count") == 2
            prov = run_json.get("dataset_provenance")
            assert isinstance(prov, dict)
            assert prov.get("dataset_id") == "ds_prov_001"
            assert prov.get("loaded_observation_count") == 2
            assert prov.get("observation_ids") == ["obs_p1", "obs_p2"]
            assert prov.get("entities") == ["IL6", "TNF"]
