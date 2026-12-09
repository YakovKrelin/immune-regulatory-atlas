import pytest
from src.conflicting_edge_ratio import compute_conflicting_edge_ratio

def test_compute_conflicting_edge_ratio_branches():
    assert compute_conflicting_edge_ratio(0, 0) == 0.0
    assert compute_conflicting_edge_ratio(2, 8) == 0.25
    assert compute_conflicting_edge_ratio(8, 8) == 1.0
    with pytest.raises(ValueError):
        compute_conflicting_edge_ratio(1, -1)
    with pytest.raises(ValueError):
        compute_conflicting_edge_ratio(-1, 5)
    with pytest.raises(ValueError):
        compute_conflicting_edge_ratio(6, 5)
    with pytest.raises(TypeError):
        compute_conflicting_edge_ratio(True, 5)
    with pytest.raises(TypeError):
        compute_conflicting_edge_ratio(1, False)
    with pytest.raises(TypeError):
        compute_conflicting_edge_ratio(1.5, 5)
    with pytest.raises(TypeError):
        compute_conflicting_edge_ratio(1, 5.0)
