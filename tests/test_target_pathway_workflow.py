import math
import pytest
from pydantic import ValidationError

from bioos import (
    GroupScoreSummary,
    ScoredTarget,
    ScoringSummary,
    TargetPathwayWorkflowResult,
    prioritize_and_aggregate_targets,
)


def _sample_records() -> list[dict]:
    return [
        {"target_id": "TP53", "metrics": {"survival": 2.0, "specificity": 1.0}},
        {"target_id": "MDM2", "metrics": {"survival": 1.5, "specificity": 1.0}},
        {"target_id": "IL6", "metrics": {"survival": 1.0, "specificity": 0.5}},
        {"target_id": "ORPHAN", "metrics": {"survival": 0.2, "specificity": 0.1}},
    ]


def test_workflow_empty_and_end_to_end():
    empty = prioritize_and_aggregate_targets([], {"survival": 1.0}, {})
    assert isinstance(empty, TargetPathwayWorkflowResult)
    assert empty.targets == []
    assert empty.pathways == []
    assert empty.summary.count == 0

    mapping = {"TP53": "p53_axis", "MDM2": "p53_axis", "IL6": "cytokines"}
    result = prioritize_and_aggregate_targets(
        _sample_records(),
        {"survival": 1.0, "specificity": 1.0},
        mapping,
        min_score=0.5,
        aggregation_method="mean",
        group_min_score=1.0,
        top_n_summary=2,
    )
    assert [t.target_id for t in result.targets] == ["TP53", "MDM2", "IL6"]
    assert [p.group for p in result.pathways] == ["p53_axis"]
    assert math.isclose(result.pathways[0].score, 1.375)
    assert result.summary.count == 2
    assert result.summary.top_n_applied == 2


def test_workflow_missing_values_and_strict_mapping():
    rows = [
        {"target_id": "G1", "metrics": {"m1": None}},
        {"target_id": "G2", "metrics": {"m1": 3.0}},
    ]
    res = prioritize_and_aggregate_targets(
        rows,
        {"m1": 1.0},
        {"G1": "grp_a", "G2": "grp_b"},
        allow_missing=True,
        missing_replacement=1.0,
        strict_mapping=True,
    )
    assert len(res.targets) == 2
    assert len(res.pathways) == 2

    with pytest.raises(KeyError):
        prioritize_and_aggregate_targets(
            rows,
            {"m1": 1.0},
            {"G2": "grp_b"},
            allow_missing=True,
            missing_replacement=1.0,
            strict_mapping=True,
        )


def test_workflow_validation_errors():
    with pytest.raises(TypeError):
        prioritize_and_aggregate_targets(
            _sample_records(),
            {"survival": 1.0, "specificity": 1.0},
            {},
            allow_missing="false",  # type: ignore[arg-type]
        )

    with pytest.raises(TypeError):
        prioritize_and_aggregate_targets(
            _sample_records(),
            {"survival": 1.0, "specificity": 1.0},
            {},
            strict_mapping=1,  # type: ignore[arg-type]
        )

    summary = ScoringSummary(
        count=1,
        top_n_applied=None,
        min_score=1.0,
        max_score=1.0,
        mean_score=1.0,
    )
    with pytest.raises(ValidationError):
        TargetPathwayWorkflowResult(
            targets=["bad"],  # type: ignore[list-item]
            pathways=[],
            summary=summary,
        )

    target = ScoredTarget(target_id="G1", score=1.0, contributions={})
    with pytest.raises(ValidationError):
        TargetPathwayWorkflowResult(
            targets=[target],
            pathways=["bad"],  # type: ignore[list-item]
            summary=summary,
        )

    pathway = GroupScoreSummary(group="grp", score=1.0, target_count=1, targets=["G1"])
    valid = TargetPathwayWorkflowResult(
        targets=[target],
        pathways=[pathway],
        summary=summary,
    )
    assert valid.targets[0].target_id == "G1"

def test_workflow_optional_network_metrics() -> None:
    res = prioritize_and_aggregate_targets(_sample_records(), {"survival": 1.0, "specificity": 1.0}, {"TP53": "p53_axis"}, observed_genes=1, total_genes=4, activating_edges=2, inhibiting_edges=2, conflicting_edges=0, total_edges=4)
    assert res.summary.pathway_coverage_ratio == 0.25
    assert res.summary.regulatory_direction_balance == 0.0
    assert res.summary.conflicting_edge_ratio == 0.0
