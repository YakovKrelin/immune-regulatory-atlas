import math
import pytest
from pydantic import ValidationError

from bioos import MetricsPipelineConfig, score_and_rank_flat_targets


def _sample_rows() -> list[dict]:
    return [
        {"target": "G1", "expr": 10.0, "stab": 100.0},
        {"target": "G2", "expr": 30.0, "stab": 200.0},
        {"target": "G3", "expr": 20.0, "stab": 300.0},
    ]


def test_pipeline_stages_and_top_n():
    assert score_and_rank_flat_targets([], {"expr_minmax": 1.0}) == []

    none_keys_ranked = score_and_rank_flat_targets(
        _sample_rows(),
        {"stab_zscore": 1.0},
        minmax_keys=None,
        zscore_keys=["stab"],
    )
    assert [r["target"] for r in none_keys_ranked] == ["G3", "G2", "G1"]

    both_no_top = score_and_rank_flat_targets(
        _sample_rows(),
        {"expr_minmax": 0.5, "stab_zscore": 0.5},
        minmax_keys=["expr", "expr"],
        zscore_keys=["stab"],
        top_n=None,
    )
    assert [r["target"] for r in both_no_top] == ["G3", "G2", "G1"]
    assert [r["rank"] for r in both_no_top] == [1, 2, 3]
    assert math.isclose(both_no_top[1]["expr_minmax"], 1.0)

    both_top1 = score_and_rank_flat_targets(
        _sample_rows(),
        {"expr_minmax": 0.5, "stab_zscore": 0.5},
        minmax_keys=["expr"],
        zscore_keys=["stab"],
        top_n=1,
    )
    assert len(both_top1) == 1
    assert both_top1[0]["target"] == "G3"


def test_pipeline_missing_values():
    rows = [
        {"target": "A", "m": None},
        {"target": "B", "m": float("nan")},
        {"target": "C", "m": 5.0},
    ]
    ranked = score_and_rank_flat_targets(
        rows,
        {"m_minmax": 1.0},
        minmax_keys=["m"],
        allow_missing=True,
        missing_value=1.0,
    )
    assert ranked[0]["target"] == "C"


def test_pipeline_errors():
    with pytest.raises(TypeError):
        score_and_rank_flat_targets(_sample_rows(), ["expr"])  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        score_and_rank_flat_targets(_sample_rows(), {"expr": 1.0}, allow_missing="yes")  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        score_and_rank_flat_targets(_sample_rows(), {"expr": 1.0}, top_n=True)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        score_and_rank_flat_targets(_sample_rows(), {"": 1.0})

    with pytest.raises(ValueError):
        score_and_rank_flat_targets(_sample_rows(), {"expr": float("nan")})

    with pytest.raises(TypeError):
        score_and_rank_flat_targets(_sample_rows(), {"expr": 1.0}, missing_value=False)

    with pytest.raises(TypeError):
        score_and_rank_flat_targets(_sample_rows(), {"expr": 1.0}, minmax_keys="expr")

    with pytest.raises(ValueError):
        score_and_rank_flat_targets(_sample_rows(), {"expr": 1.0}, minmax_keys=[123])  # type: ignore[list-item]

    with pytest.raises(ValueError):
        score_and_rank_flat_targets(_sample_rows(), {"expr": 1.0}, minmax_keys=["  "])

    with pytest.raises(ValueError):
        score_and_rank_flat_targets(
            _sample_rows(),
            {"expr": 1.0},
            minmax_keys=["expr"],
            zscore_keys=["expr"],
        )

    with pytest.raises(ValidationError):
        MetricsPipelineConfig(weights={})

    with pytest.raises(ValidationError):
        MetricsPipelineConfig(weights={"expr": 1.0}, top_n=0)

    with pytest.raises(ValidationError):
        MetricsPipelineConfig(weights={"expr": 1.0}, target_key="   ")

    with pytest.raises(ValidationError):
        MetricsPipelineConfig(weights={"  ": 1.0})

    with pytest.raises(ValidationError):
        MetricsPipelineConfig(weights={"expr": float("inf")})

    with pytest.raises(ValidationError):
        MetricsPipelineConfig(weights={"expr": 1.0}, missing_value=float("nan"))