import pytest
from src.new_feature_module import normalize_score

def test_normalize_score_branches():
    assert normalize_score(0.5) == 0.5
    assert normalize_score(-0.2) == 0.0
    assert normalize_score(1.4) == 1.0
    with pytest.raises(TypeError):
        normalize_score("0.5")
