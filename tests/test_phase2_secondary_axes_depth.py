from __future__ import annotations

from pathlib import Path
import pytest

try:
    import yaml
except Exception:  # pragma: no cover
    yaml = None

SECONDARY_AXIS_TOKENS = [
    "inflammation_hypoxia",
    "inflammation_interferon",
    "inflammation_tnf_il1",
    "hypoxia_cell_composition",
    "immune_regulation_inflammation",
    "tumor_microenvironment",
    "systemic_integration",
]

def _matching_yamls(repo_root: Path, token: str) -> list[Path]:
    hits: list[Path] = []
    for ext in ("*.yaml", "*.yml"):
        for p in repo_root.rglob(ext):
            rel = str(p.relative_to(repo_root)).replace("\\", "/").lower()
            if ".git/" in rel or rel.startswith("v121_contract/") or rel.startswith("v122_contract/"):
                continue
            if token in rel:
                hits.append(p)
    return sorted(set(hits))

@pytest.mark.parametrize("token", SECONDARY_AXIS_TOKENS)
def test_phase2_secondary_axis_yaml_hygiene_and_parse(token: str) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    matches = _matching_yamls(repo_root, token)
    assert matches, f"No YAML files found for secondary axis token: {token}"
    for path in matches:
        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM in {path}"
        assert b"\r\n" not in raw, f"CRLF in {path}"
        assert len(raw) > 0, f"Empty YAML: {path}"
        if yaml is not None:
            parsed = yaml.safe_load(raw.decode("utf-8"))
            assert parsed is not None, f"YAML parsed to None: {path}"
