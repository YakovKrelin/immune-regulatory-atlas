"""Deterministic expansion tests for Phases 4-5 (Days 91-103 and 111-120)."""

from __future__ import annotations

import hashlib
from pathlib import Path
import pytest

PHASE4_5_BANDS: tuple[tuple[str, str, int, int], ...] = (
    ("91-103", "phase4_integration_and_governance", 91, 103),
    ("111-120", "phase5_release_and_closeout", 111, 120),
)

KEY_DOCS: tuple[str, ...] = (
    "docs/core/README.md",
    "docs/release/PHASE3_UI_ARCHITECTURE.md",
)

V131_ARTIFACTS: tuple[str, ...] = (
    "v131_contract/RELEASE_GATE_STATUS_v131.md",
    "v131_contract/SHA256SUMS_v131.csv",
    "src/immune_atlas/v131_slice_1.py",
    "tests/release/test_v131_slice_1_scaffold.py",
    "src/immune_atlas/v131_slice_2.py",
    "tests/release/test_v131_slice_2_scaffold.py",
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def test_phase4_5_bands_are_ordered_disjoint_and_complete() -> None:
    assert len(PHASE4_5_BANDS) == 2
    spans = [b[0] for b in PHASE4_5_BANDS]
    assert spans == ["91-103", "111-120"]

    for _, _, start_day, end_day in PHASE4_5_BANDS:
        assert start_day < end_day

    p4_start, p4_end = PHASE4_5_BANDS[0][2], PHASE4_5_BANDS[0][3]
    p5_start, p5_end = PHASE4_5_BANDS[1][2], PHASE4_5_BANDS[1][3]
    assert p4_end < p5_start
    assert (p4_end - p4_start + 1) == 13
    assert (p5_end - p5_start + 1) == 10


@pytest.mark.parametrize("rel_path", KEY_DOCS)
def test_key_release_docs_utf8_no_bom_and_lf(rel_path: str) -> None:
    target = _repo_root() / rel_path
    assert target.is_file(), f"Missing doc: {rel_path}"
    raw = target.read_bytes()
    assert len(raw) > 0, f"Empty doc: {rel_path}"
    assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {rel_path}"
    assert b"\r\n" not in raw, f"CRLF found in {rel_path}"
    raw.decode("utf-8")


@pytest.mark.parametrize("rel_path", V131_ARTIFACTS)
def test_v131_release_artifacts_present_and_clean(rel_path: str) -> None:
    target = _repo_root() / rel_path
    assert target.is_file(), f"Missing v131 artifact: {rel_path}"
    raw = target.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {rel_path}"
    assert b"\r\n" not in raw, f"CRLF found in {rel_path}"
    digest = hashlib.sha256(raw).hexdigest()
    assert len(digest) == 64


def test_v131_contract_manifest_matches_hashes() -> None:
    contract_dir = _repo_root() / "v131_contract"
    sums_path = contract_dir / "SHA256SUMS_v131.csv"
    lines = [
        ln.strip()
        for ln in sums_path.read_text(encoding="utf-8").splitlines()[1:]
        if ln.strip()
    ]
    assert len(lines) > 0
    for ln in lines:
        fname, expected = ln.split(",", 1)
        artifact = contract_dir / fname
        assert artifact.is_file(), f"Missing manifest file: {fname}"
        actual = hashlib.sha256(artifact.read_bytes()).hexdigest()
        assert actual == expected, f"SHA-256 mismatch for {fname}"


def test_guarded_contracts_v121_to_v128_remain_present() -> None:
    root = _repo_root()
    for version in range(121, 129):
        contract_dir = root / f"v{version}_contract"
        assert contract_dir.is_dir(), f"Missing {contract_dir}"


def test_existing_phase4_5_depth_tests_exist() -> None:
    root = _repo_root()
    for rel in (
        "tests/test_phase4_phase5_depth.py",
        "tests/test_phases2_5_behavior_integration.py",
    ):
        assert (root / rel).is_file(), f"Missing existing Phase 4-5 test: {rel}"
