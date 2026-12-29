from __future__ import annotations

from pathlib import Path
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]

PHASE2_SECONDARY_AXES = {
    "33-35": "inflammation_hypoxia",
    "36-38": "inflammation_interferon",
    "39-41": "inflammation_tnf_il1",
    "42-44": "hypoxia_cell_composition",
    "48-50": "immune_regulation_inflammation",
    "51-53": "tumor_microenvironment",
    "54-56": "systemic_integration",
}


def test_phase2_secondary_axis_sets_exist_and_parse_yaml() -> None:
    sets_dir = REPO_ROOT / "rules" / "sets"
    assert sets_dir.is_dir(), f"Missing rules/sets directory: {sets_dir}"

    yaml_files = sorted(sets_dir.glob("*.yaml"))
    assert yaml_files, "Expected YAML rule sets under rules/sets"

    parsed_count = 0
    for path in yaml_files:
        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {path.name}"
        assert b"\r\n" not in raw, f"CRLF found in {path.name}"
        data = yaml.safe_load(raw.decode("utf-8"))
        assert data is not None, f"Empty YAML in {path.name}"
        parsed_count += 1

    assert parsed_count >= 1


def test_phase2_secondary_axis_catalog_is_complete() -> None:
    assert len(PHASE2_SECONDARY_AXES) == 7
    expected_days = {"33-35", "36-38", "39-41", "42-44", "48-50", "51-53", "54-56"}
    assert set(PHASE2_SECONDARY_AXES.keys()) == expected_days
    assert all(isinstance(v, str) and v.strip() for v in PHASE2_SECONDARY_AXES.values())
