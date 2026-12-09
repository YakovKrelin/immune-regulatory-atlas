from __future__ import annotations

from pathlib import Path
import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi import FastAPI
from fastapi.testclient import TestClient

from hypothesis_engine_v0_1.api import create_app, router


def test_list_and_load_fixtures_endpoints() -> None:
    test_app = FastAPI()
    test_app.include_router(router)
    client = TestClient(test_app)

    resp = client.get("/v0.1/hypothesis-engine/fixtures")
    assert resp.status_code == 200
    fixtures = resp.json()["fixtures"]
    assert isinstance(fixtures, list)

    if fixtures:
        first_fixture = fixtures[0]
        loaded = client.get("/v0.1/hypothesis-engine/fixtures/load", params={"path": first_fixture})
        assert loaded.status_code == 200
        assert isinstance(loaded.json(), dict)

    bad_path = client.get("/v0.1/hypothesis-engine/fixtures/load", params={"path": "../pyproject.toml"})
    assert bad_path.status_code == 400

    missing_json = client.get(
        "/v0.1/hypothesis-engine/fixtures/load",
        params={"path": "tests/biological_cases/does_not_exist.json"},
    )
    assert missing_json.status_code == 400


def test_serve_ui_root_found_and_missing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    app = create_app()
    client = TestClient(app)

    fake_api_file = tmp_path / "hypothesis_engine_v0_1" / "api.py"
    fake_api_file.parent.mkdir(parents=True, exist_ok=True)
    fake_api_file.write_text("# stub", encoding="utf-8")

    import hypothesis_engine_v0_1.api as api_mod
    monkeypatch.setattr(api_mod, "_Path", lambda p: Path(fake_api_file) if str(p).endswith("api.py") else Path(p))

    missing_resp = client.get("/")
    assert missing_resp.status_code == 404

    web_dir = tmp_path / "web"
    web_dir.mkdir(parents=True, exist_ok=True)
    (web_dir / "index.html").write_text("<html><body>Atlas UI</body></html>", encoding="utf-8")

    ok_resp = client.get("/")
    assert ok_resp.status_code == 200
    assert "Atlas UI" in ok_resp.text
