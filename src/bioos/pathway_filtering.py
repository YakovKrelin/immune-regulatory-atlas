from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from bioos.pathway_aggregation import GroupScoreSummary


def _coerce_finite_float(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"Параметр '{label}' должен быть числом.")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Параметр '{label}' должен быть конечным числом.")
    return number


def _normalize_group_filter_set(
    groups: Iterable[str] | None,
    label: str,
) -> set[str] | None:
    if groups is None:
        return None
    if isinstance(groups, (str, bytes)) or not isinstance(groups, Iterable):
        raise TypeError(f"Параметр '{label}' должен быть итерируемой коллекцией строк.")

    normalized: set[str] = set()
    for raw_name in groups:
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise ValueError(f"Элемент '{label}' должен быть непустой строкой.")
        normalized.add(raw_name.strip())
    return normalized


class PathwayFilterCriteria(BaseModel):
    """Параметры фильтрации агрегированных путей/групп с проверкой через Pydantic v2."""

    model_config = ConfigDict(strict=True)

    min_score: float | None = None
    min_targets: int | None = None
    include_groups: set[str] | None = None
    exclude_groups: set[str] | None = None

    @field_validator("min_score")
    @classmethod
    def _validate_min_score(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Параметр 'min_score' должен быть конечным числом.")
        return value

    @field_validator("min_targets")
    @classmethod
    def _validate_min_targets(cls, value: int | None) -> int | None:
        if value is not None and value <= 0:
            raise ValueError("Параметр 'min_targets' должен быть положительным целым числом.")
        return value

    @model_validator(mode="after")
    def _validate_group_sets(self) -> PathwayFilterCriteria:
        if self.include_groups is not None and self.exclude_groups is not None:
            overlap = self.include_groups & self.exclude_groups
            if overlap:
                overlap_list = ", ".join(sorted(overlap))
                raise ValueError(
                    f"Группы не могут одновременно входить в include_groups и exclude_groups: {overlap_list}."
                )
        return self


def _coerce_group_summary(item: Any) -> GroupScoreSummary:
    if isinstance(item, GroupScoreSummary):
        return item
    if isinstance(item, Mapping):
        raw_targets = item.get("targets")
        if raw_targets is None:
            raw_id = item.get("group")
            target_label = raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else "UNKNOWN"
            raw_targets = [target_label]
        return GroupScoreSummary(
            group=item.get("group"),  # type: ignore[arg-type]
            score=item.get("score"),  # type: ignore[arg-type]
            target_count=item.get("target_count"),  # type: ignore[arg-type]
            targets=raw_targets,  # type: ignore[arg-type]
        )
    raise TypeError("Каждый элемент должен быть GroupScoreSummary или отображением.")


def filter_group_summaries(
    summaries: Iterable[GroupScoreSummary | Mapping[str, Any]],
    *,
    min_score: float | int | None = None,
    min_targets: int | None = None,
    include_groups: Iterable[str] | None = None,
    exclude_groups: Iterable[str] | None = None,
) -> list[GroupScoreSummary]:
    """Фильтрует сводки путей/групп по порогу оценки, числу мишеней и спискам групп."""
    coerced_min_score = (
        None if min_score is None else _coerce_finite_float(min_score, "min_score")
    )
    if min_targets is not None and (isinstance(min_targets, bool) or not isinstance(min_targets, int)):
        raise TypeError("Параметр 'min_targets' должен быть целым числом или None.")

    inc_set = _normalize_group_filter_set(include_groups, "include_groups")
    exc_set = _normalize_group_filter_set(exclude_groups, "exclude_groups")

    criteria = PathwayFilterCriteria(
        min_score=coerced_min_score,
        min_targets=min_targets,
        include_groups=inc_set,
        exclude_groups=exc_set,
    )

    items = [_coerce_group_summary(entry) for entry in summaries]
    if not items:
        return []

    filtered: list[GroupScoreSummary] = []
    for entry in items:
        if criteria.min_score is not None and entry.score < criteria.min_score:
            continue
        if criteria.min_targets is not None and entry.target_count < criteria.min_targets:
            continue
        if criteria.include_groups is not None and entry.group not in criteria.include_groups:
            continue
        if criteria.exclude_groups is not None and entry.group in criteria.exclude_groups:
            continue
        filtered.append(entry)

    return filtered