from __future__ import annotations

from collections.abc import Iterable, Mapping

import math

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator

from bioos.target_scoring import ScoredTarget

AggregationMethod = Literal["mean", "max", "sum"]

_ALLOWED_METHODS: set[str] = {"mean", "max", "sum"}

class GroupScoreSummary(BaseModel):

    """Aggregated assessment of a target group (paths, module, or feature)."""

    model_config = ConfigDict(strict=True)

    group: str

    score: float

    target_count: int

    targets: list[str]

    @field_validator("group")

    @classmethod

    def _validate_group(cls, value: str) -> str:

        cleaned = value.strip()

        if not cleaned:

            raise ValueError("The group name should not be empty.")
        return cleaned

    @field_validator("score")

    @classmethod

    def _validate_score(cls, value: float) -> float:

        if not math.isfinite(value):

            raise ValueError("Aggregated estimate must be a finite number.")
        return value

    @field_validator("target_count")

    @classmethod

    def _validate_count(cls, value: int) -> int:

        if value <= 0:

            raise ValueError("The number of targets in the group must be positive.")
        return value

class _GroupMappingPayload(BaseModel):

    """Validation of the target_id -> group mapping dictionary through Pydantic v2."""

    model_config = ConfigDict(strict=True)

    mapping: dict[str, str]

    @field_validator("mapping")

    @classmethod

    def _validate_mapping(cls, value: dict[str, str]) -> dict[str, str]:

        normalized: dict[str, str] = {}

        for raw_target, raw_group in value.items():

            target_id = raw_target.strip()

            if not target_id:

                raise ValueError("The key target_id in group_mapping should not be empty.")

            group_name = raw_group.strip()

            if not group_name:

                raise ValueError(

                    f"The group name for target '{target_id}' in group_mapping should not be empty.")

            normalized[target_id] = group_name

        return normalized

def _validate_method(method: str) -> AggregationMethod:

    if not isinstance(method, str) or method not in _ALLOWED_METHODS:

        raise ValueError(

            f"Unsupported aggregation method '{method}'. Allowed: 'mean', 'max', 'sum'.")


    return method  # type: ignore[return-value]

def _extract_target_and_score(item: Any) -> tuple[str, float]:

    if isinstance(item, ScoredTarget):

        raw_id = item.target_id

        raw_score = item.score

    elif isinstance(item, Mapping):

        raw_id = item.get("target_id")

        raw_score = item.get("score")

    else:

        raise TypeError("Each entry must be a ScoredTarget or a mapping.")

    if not isinstance(raw_id, str) or not raw_id.strip():

        raise ValueError("The 'target_id' field must be a non-empty string.")

    target_id = raw_id.strip()

    if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):

        raise TypeError(f"The 'score' estimate for target '{target_id}' must be a number.")

    score = float(raw_score)

    if not math.isfinite(score):

        raise ValueError(f"The 'score' estimate for the target '{target_id}' must be a finite number.")

    return target_id, score

def _combine_group_scores(scores: list[float], method: AggregationMethod) -> float:

    if method == "sum":

        return sum(scores)

    if method == "max":

        return max(scores)

    return sum(scores) / len(scores)

def aggregate_scored_targets(

    targets: Iterable[ScoredTarget | Mapping[str, Any]],

    group_mapping: Mapping[str, str],

    *,

    method: AggregationMethod = "mean",

    default_group: str = "unassigned",

    strict_mapping: bool = False,

) -> list[GroupScoreSummary]:

    """Aggregates target assessments by groups with Pydantic v2 validation."""

    if not isinstance(group_mapping, Mapping):

        raise TypeError("The 'group_mapping' parameter must be a dictionary/mapping.")

    validated_method = _validate_method(method)

    if not isinstance(default_group, str) or not default_group.strip():

        raise ValueError("The 'default_group' parameter must be a non-empty string.")

    fallback_group = default_group.strip()

    normalized_mapping = _GroupMappingPayload(mapping=dict(group_mapping)).mapping

    target_list = list(targets)

    if not target_list:

        return []

    grouped_scores: dict[str, list[float]] = {}

    grouped_targets: dict[str, list[str]] = {}

    for item in target_list:

        target_id, score = _extract_target_and_score(item)

        if target_id in normalized_mapping:

            group_name = normalized_mapping[target_id]

        elif strict_mapping:

            raise KeyError(f"Target '{target_id}' is not present in group_mapping.")
        else:

            group_name = fallback_group

        grouped_scores.setdefault(group_name, []).append(score)

        grouped_targets.setdefault(group_name, []).append(target_id)

    summaries: list[GroupScoreSummary] = []

    for group_name, scores in grouped_scores.items():

        agg_score = _combine_group_scores(scores, validated_method)

        summaries.append(

            GroupScoreSummary(

                group=group_name,

                score=agg_score,

                target_count=len(scores),

                targets=grouped_targets[group_name],

            )

        )

    summaries.sort(key=lambda entry: (-entry.score, entry.group))

    return summaries