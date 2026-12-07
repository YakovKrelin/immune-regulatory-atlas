import math
import pytest
from pydantic import ValidationError

from bioos import (
    ScoredTarget,
    ScoringSummary,
    flatten_scored_targets,
    summarize_target_scores,
)


def _sample_scored() -> list[ScoredTarget]:
    return [
        ScoredTarget(target_id="G1", score=2.0, contributions={"m1": 1.2, "m2": 0.8}),
        ScoredTarget(target_id="G2", score=1.0, contributions={"m1": 0.6, "m2": 0.4}),
        ScoredTarget(target_id="G3", score=0.5, contributions={"m1": 0.3, "m2": 0.2}),
    ]


def test_summarize_empty_and_populated():
    empty_summary = summarize_target_scores([])
    assert isinstance(empty_summary, ScoringSummary)
    assert empty_summary.count == 0
    assert empty_summary.top_n_applied is None
    assert empty_summary.min_score is None
    assert empty_summary.max_score is None
    assert empty_summary.mean_score is None

    summary = summarize_target_scores(_sample_scored())
    assert summary.count == 3
    assert summary.top_n_applied is None
    assert math.isclose(summary.min_score or 0.0, 0.5)
    assert math.isclose(summary.max_score or 0.0, 2.0)
    assert math.isclose(summary.mean_score or 0.0, 3.5 / 3.0)

    top2 = summarize_target_scores(_sample_scored(), top_n=2)
    assert top2.count == 2
    assert top2.top_n_applied == 2
    assert math.isclose(top2.min_score or 0.0, 1.0)
    assert math.isclose(top2.max_score or 0.0, 2.0)
    assert math.isclose(top2.mean_score or 0.0, 1.5)


def test_flatten_scored_targets_and_dict_inputs():
    flat = flatten_scored_targets(_sample_scored(), contribution_prefix="w_")
    assert flat == [
        {"target_id": "G1", "score": 2.0, "w_m1": 1.2, "w_m2": 0.8},
        {"target_id": "G2", "score": 1.0, "w_m1": 0.6, "w_m2": 0.4},
        {"target_id": "G3", "score": 0.5, "w_m1": 0.3, "w_m2": 0.2},
    ]

    from_dict = summarize_target_scores([{"target_id": "X1", "score": 4.0}])
    assert from_dict.count == 1
    assert math.isclose(from_dict.mean_score or 0.0, 4.0)


def test_summary_and_flatten_validation_errors():
    with pytest.raises(TypeError):
        summarize_target_scores(_sample_scored(), top_n=True)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        summarize_target_scores(_sample_scored(), top_n=0)

    with pytest.raises(TypeError):
        summarize_target_scores(["bad_entry"])  # type: ignore[list-item]

    with pytest.raises(ValueError):
        summarize_target_scores([{"target_id": "  ", "score": 1.0}])

    with pytest.raises(TypeError):
        summarize_target_scores([{"target_id": "G1", "score": True}])

    with pytest.raises(ValueError):
        summarize_target_scores([{"target_id": "G1", "score": float("nan")}])

    with pytest.raises(TypeError):
        flatten_scored_targets([{"target_id": "G1", "score": 1.0, "contributions": "bad"}])

    with pytest.raises(ValueError):
        flatten_scored_targets([{"target_id": "G1", "score": 1.0, "contributions": {"": 1.0}}])

    with pytest.raises(ValueError):
        flatten_scored_targets(_sample_scored(), contribution_prefix="   ")

    with pytest.raises(ValidationError):
        ScoringSummary(count=-1, top_n_applied=None, min_score=None, max_score=None, mean_score=None)

    with pytest.raises(ValidationError):
        ScoringSummary(count=1, top_n_applied=0, min_score=1.0, max_score=1.0, mean_score=1.0)

    with pytest.raises(ValidationError):
        ScoringSummary(
            count=1,
            top_n_applied=None,
            min_score=float("inf"),
            max_score=1.0,
            mean_score=1.0,
        )

def test_summarize_optional_network_metrics() -> None:
    s = summarize_target_scores(_sample_scored(), observed_genes=3, total_genes=12, activating_edges=3, inhibiting_edges=1, conflicting_edges=2, total_edges=8)
    assert s.pathway_coverage_ratio == 0.25
    assert s.regulatory_direction_balance == 0.5
    assert s.conflicting_edge_ratio == 0.25
    with pytest.raises(ValueError):
        summarize_target_scores(_sample_scored(), observed_genes=3)


def test_optional_network_metrics_edge_cases_and_validation() -> None:
    with pytest.raises(ValueError):
        summarize_target_scores(_sample_scored(), total_genes=10)

    with pytest.raises(ValueError):
        summarize_target_scores(_sample_scored(), activating_edges=2)

    with pytest.raises(ValueError):
        summarize_target_scores(_sample_scored(), inhibiting_edges=2)

    with pytest.raises(ValueError):
        summarize_target_scores(_sample_scored(), conflicting_edges=1)

    with pytest.raises(ValueError):
        summarize_target_scores(_sample_scored(), total_edges=4)

    with pytest.raises(ValidationError):
        ScoringSummary(
            count=1,
            top_n_applied=None,
            min_score=1.0,
            max_score=1.0,
            mean_score=1.0,
            pathway_coverage_ratio=float("nan"),
        )

    with pytest.raises(ValidationError):
        ScoringSummary(
            count=1,
            top_n_applied=None,
            min_score=1.0,
            max_score=1.0,
            mean_score=1.0,
            regulatory_direction_balance=float("inf"),
        )

    with pytest.raises(ValidationError):
        ScoringSummary(
            count=1,
            top_n_applied=None,
            min_score=1.0,
            max_score=1.0,
            mean_score=1.0,
            conflicting_edge_ratio=float("-inf"),
        )
