import math
import pytest
from pydantic import ValidationError

from bioos import ScoredTarget, prioritize_records, rank_targets_by_weighted_metrics
from bioos.target_scoring import TargetRecordSchema, WeightsSchema


def test_rank_targets_weighted_and_tie_breaker():
    targets = [
        {"target_id": "TP53", "metrics": {"survival": 1.0, "specificity": 0.5}},
        {"target_id": "BRCA1", "metrics": {"survival": 2.0, "specificity": 1.0}},
        {"target_id": "ATM", "metrics": {"survival": 2.0, "specificity": 1.0}},
    ]
    weights = {"survival": 3.0, "specificity": 1.0}

    ranked = rank_targets_by_weighted_metrics(targets, weights)

    assert [item.target_id for item in ranked] == ["ATM", "BRCA1", "TP53"]
    assert isinstance(ranked[0], ScoredTarget)
    assert math.isclose(ranked[0].score, 1.75)
    assert math.isclose(ranked[0].contributions["survival"], 1.5)
    assert math.isclose(ranked[0].contributions["specificity"], 0.25)
    assert math.isclose(ranked[2].score, 0.875)


def test_rank_targets_empty_input_and_default_metric_value():
    assert rank_targets_by_weighted_metrics([], {"m1": 1.0}) == []

    ranked = rank_targets_by_weighted_metrics(
        [{"target_id": "GENE_A", "metrics": {"m1": 4.0}}],
        {"m1": 1.0, "m2": 1.0},
        default_metric_value=2.0,
    )
    assert len(ranked) == 1
    assert math.isclose(ranked[0].score, 3.0)
    assert math.isclose(ranked[0].contributions["m1"], 2.0)
    assert math.isclose(ranked[0].contributions["m2"], 1.0)


def test_none_and_nan_handling():
    records = [
        {"target_id": "G1", "metrics": {"m1": None, "m2": float("nan")}},
        {"target_id": "G2", "metrics": {"m1": 4.0, "m2": 2.0}},
    ]

    with pytest.raises(ValueError):
        rank_targets_by_weighted_metrics(records, {"m1": 1.0, "m2": 1.0})

    with pytest.raises(ValueError):
        rank_targets_by_weighted_metrics(
            [{"target_id": "G1", "metrics": {"m1": float("nan")}}],
            {"m1": 1.0},
        )

    ranked_default = rank_targets_by_weighted_metrics(
        records,
        {"m1": 1.0, "m2": 1.0},
        default_metric_value=1.0,
        allow_missing=True,
    )
    g1 = next(item for item in ranked_default if item.target_id == "G1")
    assert math.isclose(g1.score, 1.0)

    ranked_custom = rank_targets_by_weighted_metrics(
        records,
        {"m1": 1.0, "m2": 1.0},
        allow_missing=True,
        missing_replacement=3.0,
    )
    g1_custom = next(item for item in ranked_custom if item.target_id == "G1")
    assert math.isclose(g1_custom.score, 3.0)


def test_prioritize_records_threshold_and_package_export():
    records = [
        {"target_id": "HIGH", "metrics": {"m1": 5.0}},
        {"target_id": "MID", "metrics": {"m1": 2.0}},
        {"target_id": "LOW", "metrics": {"m1": 0.5}},
    ]
    weights = {"m1": 1.0}

    unfiltered = prioritize_records(records, weights)
    assert [r.target_id for r in unfiltered] == ["HIGH", "MID", "LOW"]

    filtered = prioritize_records(records, weights, min_score=2.0)
    assert [r.target_id for r in filtered] == ["HIGH", "MID"]

    with pytest.raises(ValueError):
        prioritize_records(records, weights, min_score=float("nan"))


def test_schema_and_container_type_guards():
    with pytest.raises(TypeError):
        rank_targets_by_weighted_metrics([{"target_id": "G1", "metrics": {"m1": 1.0}}], ["m1"])  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        rank_targets_by_weighted_metrics(["not_a_mapping"], {"m1": 1.0})  # type: ignore[list-item]

    with pytest.raises(TypeError):
        WeightsSchema._validate_weights({"m1": True})  # type: ignore[dict-item]

    with pytest.raises(TypeError):
        TargetRecordSchema._validate_metrics({"m1": True})  # type: ignore[dict-item]

    with pytest.raises(ValidationError):
        TargetRecordSchema(target_id="G1", metrics={"m1": float("inf")})


@pytest.mark.parametrize(
    ("weights", "exc_type"),
    [
        ({}, ValidationError),
        ({"m1": True}, ValidationError),
        ({"m1": "bad"}, ValidationError),
        ({"m1": 0.0}, ValidationError),
        ({"m1": -2.0}, ValidationError),
        ({"m1": float("inf")}, ValidationError),
        ({"m1": float("nan")}, ValidationError),
    ],
)
def test_invalid_weights_raise(weights, exc_type):
    with pytest.raises(exc_type):
        rank_targets_by_weighted_metrics(
            [{"target_id": "G1", "metrics": {"m1": 1.0}}],
            weights,
        )


@pytest.mark.parametrize("bad_default", [False, "1.0", float("nan"), float("inf")])
def test_invalid_default_metric_value_raises(bad_default):
    with pytest.raises((TypeError, ValueError)):
        rank_targets_by_weighted_metrics(
            [{"target_id": "G1", "metrics": {"m1": 1.0}}],
            {"m1": 1.0},
            default_metric_value=bad_default,
        )


@pytest.mark.parametrize(
    ("target_entry", "exc_type"),
    [
        ({"target_id": "", "metrics": {"m1": 1.0}}, ValidationError),
        ({"target_id": "   ", "metrics": {"m1": 1.0}}, ValidationError),
        ({"metrics": {"m1": 1.0}}, ValidationError),
        ({"target_id": "G1", "metrics": {}}, ValidationError),
        ({"target_id": "G1", "metrics": "not_a_map"}, ValidationError),
        ({"target_id": "G1", "metrics": {"m1": True}}, ValidationError),
        ({"target_id": "G1", "metrics": {"m1": float("nan")}}, ValueError),
    ],
)
def test_invalid_target_entries_raise(target_entry, exc_type):
    with pytest.raises(exc_type):
        rank_targets_by_weighted_metrics([target_entry], {"m1": 1.0})