from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from bioos.pathway_aggregation import GroupScoreSummary


def _coerce_finite_float(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"Parameter '{label}' must be a number.")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Parameter '{label}' must be a finite number.")
    return number


def _normalize_group_set(groups: Iterable[str] | None, label: str) -> set[str] | None:
    if groups is None:
        return None
    if isinstance(groups, (str, bytes)) or not isinstance(groups, Iterable):
        raise TypeError(f"Parameter '{label}' must be an iterable collection of strings.")

    normalized: set[str] = set()
    for name in groups:
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Element '{label}' must be a non-empty string.")
        normalized.add(name.strip())
    return normalized


class PathwayFilterCriteria(BaseModel):
    """Filtering parameters for aggregated paths/groups with validation through Pydantic v2."""

    model_config = ConfigDict(strict=True)

    min_score: float | None = None
    min_targets: int | None = None
    include_groups: set[str] | None = None
    exclude_groups: set[str] | None = None

    @field_validator("min_score")
    @classmethod
    def _validate_min_score(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("The 'min_score' parameter should be a finite number.")
        return value

    @field_validator("min_targets")
    @classmethod
    def _validate_min_targets(cls, value: int | None) -> int | None:
        if value is not None and value <= 0:
            raise ValueError("The 'min_targets' parameter should be a positive integer.")
        return value

    @model_validator(mode="after")
    def _validate_group_sets(self) -> PathwayFilterCriteria:
        if self.include_groups is not None and self.exclude_groups is not None:
            overlap = self.include_groups & self.exclude_groups
            if overlap:
                names = ", ".join(sorted(overlap))
                raise ValueError(
f"Groups cannot simultaneously be in include_groups and exclude_groups: {names}."
                )
        return self


def _default_targets(group_value: Any) -> list[str]:
    if isinstance(group_value, str):
        cleaned = group_value.strip()
        if cleaned:
            return [cleaned]
    return ["UNKNOWN"]


def _coerce_summary(item: Any) -> GroupScoreSummary:
    if isinstance(item, GroupScoreSummary):
        return item
    if isinstance(item, Mapping):
        raw_group = item.get("group")
        raw_targets = item.get("targets")
        targets = _default_targets(raw_group) if raw_targets is None else raw_targets
        return GroupScoreSummary(
            group=raw_group,  # type: ignore[arg-type]
            score=item.get("score"),  # type: ignore[arg-type]
            target_count=item.get("target_count"),  # type: ignore[arg-type]
            targets=targets,  # type: ignore[arg-type]
        )
    raise TypeError("Each element must be a GroupScoreSummary or a representation.")


def _matches_criteria(summary: GroupScoreSummary, criteria: PathwayFilterCriteria) -> bool:
    if criteria.min_score is not None and summary.score < criteria.min_score:
        return False
    if criteria.min_targets is not None and summary.target_count < criteria.min_targets:
        return False
    if criteria.include_groups is not None and summary.group not in criteria.include_groups:
        return False
    if criteria.exclude_groups is not None and summary.group in criteria.exclude_groups:
        return False
    return True


def filter_group_summaries(
    summaries: Iterable[GroupScoreSummary | Mapping[str, Any]],
    *,
    min_score: float | int | None = None,
    min_targets: int | None = None,
    include_groups: Iterable[str] | None = None,
    exclude_groups: Iterable[str] | None = None,
) -> list[GroupScoreSummary]:
    """Filters path/group summaries by score threshold, number of targets, and group lists."""
    parsed_min_score = (
        None if min_score is None else _coerce_finite_float(min_score, "min_score")
    )
    if min_targets is not None and (isinstance(min_targets, bool) or not isinstance(min_targets, int)):
        raise TypeError("The 'min_targets' parameter must be an integer or None.")

    criteria = PathwayFilterCriteria(
        min_score=parsed_min_score,
        min_targets=min_targets,
        include_groups=_normalize_group_set(include_groups, "include_groups"),
        exclude_groups=_normalize_group_set(exclude_groups, "exclude_groups"),
    )

    items = [_coerce_summary(entry) for entry in summaries]
    if not items:
        return []

    return [entry for entry in items if _matches_criteria(entry, criteria)]