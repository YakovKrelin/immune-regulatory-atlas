import pytest
from pydantic import ValidationError

from bioos import (
    min_max_scale_metrics,
    rank_flat_records_by_weighted_metrics,
    zscore_normalize_metrics,
)


@pytest.fixture
def sample_targets():
    return [
        {"target": "GENE_A", "expression": 10.0, "stability": 100.0},
        {"target": "GENE_B", "expression": 30.0, "stability": 200.0},
        {"target": "GENE_C", "expression": 20.0, "stability": 300.0},
    ]


def test_empty_inputs():
    assert min_max_scale_metrics([], ["expression"]) == []
    assert zscore_normalize_metrics([], ["stability"]) == []
    assert rank_flat_records_by_weighted_metrics([], {"m": 1.0}) == []


def test_min_max_and_zscore_and_rank(sample_targets):
    step1 = min_max_scale_metrics(sample_targets, ["expression"])
    step2 = zscore_normalize_metrics(step1, ["stability"])
    ranked = rank_flat_records_by_weighted_metrics(
        step2,
        weights={"expression_minmax": 0.4, "stability_zscore": 0.6},
    )

    assert [r["target"] for r in ranked] == ["GENE_C", "GENE_B", "GENE_A"]
    assert [r["rank"] for r in ranked] == [1, 2, 3]


def test_flat_missing_values_allowed():
    rows = [
        {"target": "T1", "m": None},
        {"target": "T2", "m": float("nan")},
        {"target": "T3", "m": 4.0},
    ]
    scaled = min_max_scale_metrics(rows, ["m"], allow_missing=True, missing_value=0.0)
    assert scaled[0]["m_minmax"] == pytest.approx(0.0)
    assert scaled[2]["m_minmax"] == pytest.approx(1.0)

    normed = zscore_normalize_metrics(rows, ["m"], allow_missing=True, missing_value=0.0)
    assert len(normed) == 3

    ranked = rank_flat_records_by_weighted_metrics(
        rows, {"m": 1.0}, allow_missing=True, missing_value=1.0
    )
    assert ranked[0]["target"] == "T3"


def test_flat_validation_errors(sample_targets):
    with pytest.raises(ValidationError):
        min_max_scale_metrics([{"target": "   ", "m": 1.0}], ["m"])

    with pytest.raises(ValueError):
        min_max_scale_metrics(sample_targets, [])

    with pytest.raises(ValueError):
        zscore_normalize_metrics(sample_targets, [])

    with pytest.raises(ValueError):
        rank_flat_records_by_weighted_metrics(sample_targets, {})

    with pytest.raises(ValueError):
        min_max_scale_metrics([{"target": "T1", "m": None}], ["m"])

    with pytest.raises(ValueError):
        min_max_scale_metrics([{"target": "T1", "m": float("nan")}], ["m"])

    with pytest.raises(TypeError):
        min_max_scale_metrics([{"target": "T1", "m": True}], ["m"])

    with pytest.raises(TypeError):
        min_max_scale_metrics([{"target": "T1", "m": "bad"}], ["m"])

    with pytest.raises(ValueError):
        min_max_scale_metrics([{"target": "T1", "m": float("inf")}], ["m"])

    with pytest.raises(ValueError):
        min_max_scale_metrics([{"target": "T1", "m": 1.0}], ["m"], missing_value=float("nan"))

    with pytest.raises(ValueError):
        rank_flat_records_by_weighted_metrics([{"target": "  ", "m": 1.0}], {"m": 1.0})