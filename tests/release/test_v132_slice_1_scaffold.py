from pathlib import Path

from immune_atlas.v132_slice_1 import (
    Slice1Record,
    summarize_v132_slice_1,
    verify_v132_contract_manifest,
)


def test_v132_slice_1_summary_is_deterministic() -> None:
    records = [
        Slice1Record(record_id="r2", axis="ifng", score=0.75, evidence_count=2),
        Slice1Record(record_id="r1", axis="ifng", score=0.25, evidence_count=1),
    ]
    first = summarize_v132_slice_1(records)
    second = summarize_v132_slice_1(reversed(records))

    assert first == second
    assert first["record_count"] == 2
    assert first["total_evidence_count"] == 3
    assert first["mean_score"] == 0.5
    assert [r["record_id"] for r in first["records"]] == ["r1", "r2"]
    assert len(first["payload_sha256"]) == 64


def test_v132_contract_manifest_parity() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    verified = verify_v132_contract_manifest(repo_root)
    assert "RELEASE_GATE_STATUS_v132.md" in verified
    assert len(verified["RELEASE_GATE_STATUS_v132.md"]) == 64
