import pytest
from src.pathway_coverage_ratio import compute_pathway_coverage

def test_compute_pathway_coverage_branches():
    assert compute_pathway_coverage(3, 12) == 0.25
    assert compute_pathway_coverage(12, 12) == 1.0
    assert compute_pathway_coverage(15, 12) == 1.0
    with pytest.raises(ValueError):
        compute_pathway_coverage(1, 0)
    with pytest.raises(ValueError):
        compute_pathway_coverage(-1, 10)
    with pytest.raises(TypeError):
        compute_pathway_coverage(True, 10)
    with pytest.raises(TypeError):
        compute_pathway_coverage(1, False)
    with pytest.raises(TypeError):
        compute_pathway_coverage(1.5, 10)
    with pytest.raises(TypeError):
        compute_pathway_coverage(1, 10.0)
