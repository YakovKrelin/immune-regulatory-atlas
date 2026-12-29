"""Deterministic verification tests for v131 slice 1 scaffold."""

from pathlib import Path

from immune_atlas.v131_slice_1 import (
    GUARDED_CONTRACTS,
    V121_PARITY_PIN,
    build_default_slice1_manifest,
)


def test_v131_slice_1_manifest_is_deterministic() -> None:
    first = build_default_slice1_manifest(("tnf_il1", "ifng", "hypoxia"))
    second = build_default_slice1_manifest(("hypoxia", "tnf_il1", "ifng"))

    assert first == second
    assert first.digest() == second.digest()
    assert first.parity_pin == V121_PARITY_PIN
    assert len(GUARDED_CONTRACTS) == 8


def test_v131_contract_gate_files_are_utf8_lf() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    gate_file = repo_root / "v131_contract" / "RELEASE_GATE_STATUS_v131.md"
    sums_file = repo_root / "v131_contract" / "SHA256SUMS_v131.csv"

    for path in (gate_file, sums_file):
        assert path.is_file(), f"Missing {path}"
        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf")
        assert b"\r\n" not in raw
        raw.decode("utf-8")
