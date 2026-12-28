import pytest

from src.workspace.v130_cycle_slice_3_api import run_v130_slice_3_summary

def test_v130_slice_3_summary_deterministic() -> None:
    base = [{"id": "R-1", "score": 0.4}, {"id": "R-2", "score": 0.6}]
    delta_a = [{"id": "R-2", "score": 0.9}, {"id": "R-3", "score": 0.2}]
    delta_b = [{"id": "R-3", "score": 0.2}, {"id": "R-2", "score": 0.9}]
    out_a = run_v130_slice_3_summary("S3-IFNG", base, delta_a)
    out_b = run_v130_slice_3_summary("S3-IFNG", base, delta_b)
    assert out_a["summary_digest"] == out_b["summary_digest"]
    assert out_a["reconciliation_digest"] == out_b["reconciliation_digest"]
    assert out_a["parity_verified"] is True
    assert out_a["reconciled_count"] == 3

def test_v130_slice_3_parity_mismatch_and_validation() -> None:
    out = run_v130_slice_3_summary("S3-IFNG", [{"id": "R-1"}], [], expected_parity_sha256="deadbeef")
    assert out["parity_verified"] is False
    with pytest.raises(ValueError):
        run_v130_slice_3_summary("", [], [])
