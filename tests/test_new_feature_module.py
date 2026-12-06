import pytest
from src.new_feature_module import clamp_unit_score

def test_clamp_unit_score_branches():
    assert clamp_unit_score(0.4) == 0.4
    assert clamp_unit_score(-0.1) == 0.0
    assert clamp_unit_score(1.5) == 1.0
    with pytest.raises(TypeError):
        clamp_unit_score(True)
