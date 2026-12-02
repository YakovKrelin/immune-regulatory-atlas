import math
import pytest

from bioos.metric_normalization import min_max_scale_metrics, zscore_normalize_metrics


def test_min_max_scale_metrics_standard_and_subset():
    records = [
        {"target_id": "G1", "metrics": {"expr": 10.0, "score": 100.0}},
        {"target_id": "G2", "metrics": {"expr": 20.0, "score": 50.0}},
        {"target_id": "G3", "metrics": {"expr": 30.0, "score": 0.0}},
    ]

    scaled = min_max_scale_metrics(records, ["expr"], feature_range=(0.0, 10.0))
    assert math.isclose(scaled[0]["metrics"]["expr"], 0.0)
    assert math.isclose(scaled[1]["metrics"]["expr"], 5.0)
    assert math.isclose(scaled[2]["metrics"]["expr"], 10.0)
    assert math.isclose(scaled[1]["metrics"]["score"], 50.0)


def test_min_max_scale_empty_and_degenerate():
    assert min_max_scale_metrics([]) == []

    records = [
        {"target_id": "G1", "metrics": {"m1": 5.0}},
        {"target_id": "G2", "metrics": {"m1": 5.0}},
    ]
    scaled = min_max_scale_metrics(records, degenerate_value=-1.0)
    assert scaled[0]["metrics"]["m1"] == -1.0
    assert scaled[1]["metrics"]["m1"] == -1.0


def test_zscore_normalize_metrics_standard_and_zero_std():
    assert zscore_normalize_metrics([]) == []

    records = [
        {"target_id": "G1", "metrics": {"a": 2.0, "const": 7.0}},
        {"target_id": "G2", "metrics": {"a": 4.0, "const": 7.0}},
        {"target_id": "G3", "metrics": {"a": 6.0, "const": 7.0}},
    ]
    normed = zscore_normalize_metrics(records, zero_std_value=0.5)

    mean_a = 4.0
    std_a = math.sqrt(sum((x - mean_a) ** 2 for x in (2.0, 4.0, 6.0)) / 3.0)
    assert math.isclose(normed[0]["metrics"]["a"], (2.0 - mean_a) / std_a)
    assert math.isclose(normed[1]["metrics"]["a"], 0.0)
    assert math.isclose(normed[2]["metrics"]["a"], (6.0 - mean_a) / std_a)
    assert normed[0]["metrics"]["const"] == 0.5
    assert normed[1]["metrics"]["const"] == 0.5
    assert normed[2]["metrics"]["const"] == 0.5


def test_normalization_validation_errors():
    valid_records = [{"target_id": "G1", "metrics": {"m1": 1.0}}]

    with pytest.raises(ValueError):
        min_max_scale_metrics(valid_records, feature_range=(1.0,))

    with pytest.raises(ValueError):
        min_max_scale_metrics(valid_records, feature_range=(5.0, 2.0))

    with pytest.raises(ValueError):
        min_max_scale_metrics(valid_records, metrics=[])

    with pytest.raises(KeyError):
        min_max_scale_metrics(valid_records, metrics=["missing_metric"])

    with pytest.raises(KeyError):
        zscore_normalize_metrics(valid_records, metrics=["missing_metric"])

    with pytest.raises(ValueError):
        min_max_scale_metrics([{"target_id": "", "metrics": {"m1": 1.0}}])

    with pytest.raises(ValueError):
        min_max_scale_metrics([{"target_id": "G1", "metrics": {}}])

    with pytest.raises(TypeError):
        min_max_scale_metrics([{"target_id": "G1", "metrics": {"m1": True}}])

    with pytest.raises(TypeError):
        min_max_scale_metrics([{"target_id": "G1", "metrics": {"m1": "bad"}}])

    with pytest.raises(ValueError):
        zscore_normalize_metrics([{"target_id": "G1", "metrics": {"m1": float("nan")}}])
