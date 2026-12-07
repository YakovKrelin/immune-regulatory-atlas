from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator

from bioos.target_scoring import ScoredTarget
from src.conflicting_edge_ratio import compute_conflicting_edge_ratio
from src.pathway_coverage_ratio import compute_pathway_coverage
from src.regulatory_direction_balance import compute_direction_balance


class ScoringSummary(BaseModel):
    model_config = ConfigDict(strict=True)

    count: int
    top_n_applied: int | None
    min_score: float | None
    max_score: float | None
    mean_score: float | None
    pathway_coverage_ratio: float | None = None
    regulatory_direction_balance: float | None = None
    conflicting_edge_ratio: float | None = None

    @field_validator("count")
    @classmethod
    def _validate_count(cls, value: int) -> int:
        if value < 0:
            raise ValueError("Field 'count' cannot be negative.")
        return value

    @field_validator("top_n_applied")
    @classmethod
    def _validate_top_n(cls, value: int | None) -> int | None:
        if value is not None and value <= 0:
            raise ValueError("Field 'top_n_applied' must be positive.")
        return value

    @field_validator(
        "min_score",
        "max_score",
        "mean_score",
        "pathway_coverage_ratio",
        "regulatory_direction_balance",
        "conflicting_edge_ratio",
    )
    @classmethod
    def _validate_optional_score(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Score value must be finite.")
        return value


def _validate_top_n_arg(top_n: int | None) -> int | None:
    if top_n is None:
        return None
    if isinstance(top_n, bool) or not isinstance(top_n, int):
        raise TypeError("Parameter 'top_n' must be an int or None.")
    if top_n <= 0:
        raise ValueError("Parameter 'top_n' must be positive.")
    return top_n


def _coerce_finite_score(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"Value '{label}' must be numeric.")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Value '{label}' must be finite.")
    return number


def _resolve_pair_metric(
    first: int | None,
    second: int | None,
    first_name: str,
    second_name: str,
    computer: Any,
) -> float | None:
    if first is None and second is None:
        return None
    if first is None or second is None:
        raise ValueError(f"Both '{first_name}' and '{second_name}' must be provided together.")
    return float(computer(first, second))


def _extract_entry(item: Any) -> tuple[str, float, dict[str, float]]:
    if isinstance(item, ScoredTarget):
        raw_id = item.target_id
        raw_score = item.score
        raw_contribs = item.contributions
    elif isinstance(item, Mapping):
        raw_id = item.get("target_id")
        raw_score = item.get("score")
        raw_contribs = item.get("contributions", {})
    else:
        raise TypeError("Each entry must be a ScoredTarget or mapping.")

    if not isinstance(raw_id, str) or not raw_id.strip():
        raise ValueError("Field 'target_id' must be a non-empty string.")
    target_id = raw_id.strip()

    score = _coerce_finite_score(raw_score, f"{target_id}.score")

    if not isinstance(raw_contribs, Mapping):
        raise TypeError(f"Field 'contributions' for '{target_id}' must be a mapping.")

    contributions: dict[str, float] = {}
    for metric_name, raw_val in raw_contribs.items():
        if not isinstance(metric_name, str) or not metric_name.strip():
            raise ValueError(f"Metric name in 'contributions' for '{target_id}' must be non-empty.")
        contributions[metric_name.strip()] = _coerce_finite_score(
            raw_val, f"{target_id}.{metric_name.strip()}"
        )

    return target_id, score, contributions


def summarize_target_scores(
    targets: Iterable[ScoredTarget | Mapping[str, Any]],
    *,
    top_n: int | None = None,
    observed_genes: int | None = None,
    total_genes: int | None = None,
    activating_edges: int | None = None,
    inhibiting_edges: int | None = None,
    conflicting_edges: int | None = None,
    total_edges: int | None = None,
) -> ScoringSummary:
    validated_top_n = _validate_top_n_arg(top_n)
    coverage_ratio = _resolve_pair_metric(
        observed_genes,
        total_genes,
        "observed_genes",
        "total_genes",
        compute_pathway_coverage,
    )
    direction_balance = _resolve_pair_metric(
        activating_edges,
        inhibiting_edges,
        "activating_edges",
        "inhibiting_edges",
        compute_direction_balance,
    )
    conflict_ratio = _resolve_pair_metric(
        conflicting_edges,
        total_edges,
        "conflicting_edges",
        "total_edges",
        compute_conflicting_edge_ratio,
    )

    raw_items = list(targets)
    if validated_top_n is not None:
        raw_items = raw_items[:validated_top_n]

    if not raw_items:
        return ScoringSummary(
            count=0,
            top_n_applied=validated_top_n,
            min_score=None,
            max_score=None,
            mean_score=None,
            pathway_coverage_ratio=coverage_ratio,
            regulatory_direction_balance=direction_balance,
            conflicting_edge_ratio=conflict_ratio,
        )

    scores: list[float] = []
    for item in raw_items:
        _, score, _ = _extract_entry(item)
        scores.append(score)

    return ScoringSummary(
        count=len(scores),
        top_n_applied=validated_top_n,
        min_score=min(scores),
        max_score=max(scores),
        mean_score=sum(scores) / len(scores),
        pathway_coverage_ratio=coverage_ratio,
        regulatory_direction_balance=direction_balance,
        conflicting_edge_ratio=conflict_ratio,
    )


def flatten_scored_targets(
    targets: Iterable[ScoredTarget | Mapping[str, Any]],
    *,
    contribution_prefix: str = "contrib_",
) -> list[dict[str, Any]]:
    if not isinstance(contribution_prefix, str) or not contribution_prefix.strip():
        raise ValueError("Parameter 'contribution_prefix' must be a non-empty string.")
    prefix = contribution_prefix.strip()

    rows: list[dict[str, Any]] = []
    for item in targets:
        target_id, score, contributions = _extract_entry(item)
        row: dict[str, Any] = {
            "target_id": target_id,
            "score": score,
        }
        for metric_name, val in contributions.items():
            row[f"{prefix}{metric_name}"] = val
        rows.append(row)

    return rows
