"""Deterministic backfill checks for Phase 2 secondary axes (Days 33-44, 48-56)."""

from __future__ import annotations

from pathlib import Path
import pytest

SECONDARY_AXES: tuple[tuple[str, str], ...] = (
    ("33-35", "inflammation_hypoxia"),
    ("36-38", "inflammation_interferon"),
    ("39-41", "inflammation_tnf_il1"),
    ("42-44", "hypoxia_cell_composition"),
    ("48-50", "immune_regulation_inflammation"),
    ("51-53", "tumor_microenvironment"),
    ("54-56", "systemic_integration"),
)


def test_phase2_secondary_axes_catalog_is_complete_and_unique() -> None:
    spans = [span for span, _ in SECONDARY_AXES]
    axes = [axis for _, axis in SECONDARY_AXES]

    assert len(SECONDARY_AXES) == 7
    assert len(set(spans)) == 7
    assert len(set(axes)) == 7


@pytest.mark.parametrize("span,axis", SECONDARY_AXES, ids=[f"{s}_{a}" for s, a in SECONDARY_AXES])
def test_phase2_secondary_axis_rules_dir_is_utf8_lf(span: str, axis: str) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    rules_dir = repo_root / "rules" / "sets"
    assert rules_dir.is_dir(), f"Missing rules/sets directory for {span} ({axis})"

    yaml_files = sorted(rules_dir.glob("*.yaml"))
    assert len(yaml_files) > 0, "Expected YAML rule sets in rules/sets"
    for path in yaml_files:
        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {path}"
        assert b"\r\n" not in raw, f"CRLF found in {path}"
        raw.decode("utf-8")


def test_guarded_contracts_v121_to_v128_remain_present() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    for version in range(121, 129):
        contract_dir = repo_root / f"v{version}_contract"
        assert contract_dir.is_dir(), f"Missing {contract_dir}"
