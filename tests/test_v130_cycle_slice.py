import pytest

from src.workspace.v130_cycle_slice_api import run_v130_slice_scaffold

def test_v130_slice_digest_order_invariant() -> None:
    a = run_v130_slice_scaffold("S1-IFNG", [{"id": "R-2"}, {"id": "R-1"}])
    b = run_v130_slice_scaffold("S1-IFNG", [{"id": "R-1"}, {"id": "R-2"}])
    assert a["slice_digest"] == b["slice_digest"]
    assert a["record_count"] == 2
    assert a["parity_sha256"] == "b378d5d51eae745ef5c7a4cd8691cd7066ddbb26"

def test_v130_slice_validation() -> None:
    with pytest.raises(ValueError):
        run_v130_slice_scaffold("", [])
