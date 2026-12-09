import pytest
from src.regulatory_direction_balance import compute_direction_balance

def test_compute_direction_balance_branches():
    assert compute_direction_balance(3, 1) == 0.5
    assert compute_direction_balance(1, 3) == -0.5
    assert compute_direction_balance(0, 0) == 0.0
    with pytest.raises(ValueError):
        compute_direction_balance(-1, 2)
    with pytest.raises(ValueError):
        compute_direction_balance(2, -1)
    with pytest.raises(TypeError):
        compute_direction_balance(True, 1)
    with pytest.raises(TypeError):
        compute_direction_balance(1, False)
    with pytest.raises(TypeError):
        compute_direction_balance(1.5, 1)
    with pytest.raises(TypeError):
        compute_direction_balance(1, 1.0)
