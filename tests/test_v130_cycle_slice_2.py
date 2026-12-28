import pytest

from src.workspace.v130_cycle_slice_2_api import run_v130_slice_2_reconciliation

def test_v130_slice_2_delta_reconciliation_deterministic() -> None:
    base = [{"id": "R-1", "score": 0.4}, {"id": "R-2", "score": 0.6}]
    delta_a = [{"id": "R-2", "score": 0.9}, {"id": "R-3", "score": 0.2}]
    delta_b = [{"id": "R-3", "score": 0.2}, {"id": "R-2", "score": 0.9}]
    out_a = run_v130_slice_2_reconciliation("S2-IFNG", base, delta_a)
    out_b = run_v130_slice_2_reconciliation("S2-IFNG", base, delta_b)
    assert out_a["reconciliation_digest"] == out_b["reconciliation_digest"]
    assert out_a["slice_1_digest"] == out_b["slice_1_digest"]
    assert out_a["reconciled_count"] == 3
    assert out_a["parity_sha256"] == "b378d5d51eae745ef5c7a4cd8691cd7066ddbb26"

def test_v130_slice_2_validation() -> None:
    with pytest.raises(ValueError):
        run_v130_slice_2_reconciliation("", [], [])
