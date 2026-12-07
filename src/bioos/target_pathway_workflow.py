from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict

from bioos.pathway_aggregation import (
    AggregationMethod,
    GroupScoreSummary,
    aggregate_scored_targets,
)
from bioos.pathway_filtering import filter_group_summaries
from bioos.scoring_summary import ScoringSummary, summarize_target_scores
from bioos.target_scoring import ScoredTarget, prioritize_records


class TargetPathwayWorkflowResult(BaseModel):
    model_config = ConfigDict(strict=True)

    targets: list[ScoredTarget]
    pathways: list[GroupScoreSummary]
    summary: ScoringSummary


def prioritize_and_aggregate_targets(
    records: Iterable[Mapping[str, Any]],
    weights: Mapping[str, float | int],
    group_mapping: Mapping[str, str],
    *,
    min_score: float | int | None = None,
    default_metric_value: float | int = 0.0,
    allow_missing: bool = False,
    missing_replacement: float | int | None = None,
    aggregation_method: AggregationMethod = "mean",
    default_group: str = "unassigned",
    strict_mapping: bool = False,
    group_min_score: float | int | None = None,
    group_min_targets: int | None = None,
    include_groups: Iterable[str] | None = None,
    exclude_groups: Iterable[str] | None = None,
    top_n_summary: int | None = None,
    observed_genes: int | None = None,
    total_genes: int | None = None,
    activating_edges: int | None = None,
    inhibiting_edges: int | None = None,
    conflicting_edges: int | None = None,
    total_edges: int | None = None,
) -> TargetPathwayWorkflowResult:
    if not isinstance(allow_missing, bool):
        raise TypeError("Parameter 'allow_missing' must be a boolean.")
    if not isinstance(strict_mapping, bool):
        raise TypeError("Parameter 'strict_mapping' must be a boolean.")

    prioritized = prioritize_records(
        records,
        weights,
        min_score=min_score,
        default_metric_value=default_metric_value,
        allow_missing=allow_missing,
        missing_replacement=missing_replacement,
    )

    aggregated = aggregate_scored_targets(
        prioritized,
        group_mapping,
        method=aggregation_method,
        default_group=default_group,
        strict_mapping=strict_mapping,
    )

    filtered_pathways = filter_group_summaries(
        aggregated,
        min_score=group_min_score,
        min_targets=group_min_targets,
        include_groups=include_groups,
        exclude_groups=exclude_groups,
    )

    summary = summarize_target_scores(
        prioritized,
        top_n=top_n_summary,
        observed_genes=observed_genes,
        total_genes=total_genes,
        activating_edges=activating_edges,
        inhibiting_edges=inhibiting_edges,
        conflicting_edges=conflicting_edges,
        total_edges=total_edges,
    )

    return TargetPathwayWorkflowResult(
        targets=prioritized,
        pathways=filtered_pathways,
        summary=summary,
    )
