from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator

from bioos.target_scoring import ScoredTarget

AggregationMethod = Literal["mean", "max", "sum"]
_ALLOWED_METHODS: set[str] = {"mean", "max", "sum"}


class GroupScoreSummary(BaseModel):
    """Агрегированная оценка группы мишеней (пути, модуля или признака)."""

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
            raise ValueError("Имя группы не должно быть пустым.")
        return cleaned

    @field_validator("score")
    @classmethod
    def _validate_score(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Агрегированная оценка должна быть конечным числом.")
        return value

    @field_validator("target_count")
    @classmethod
    def _validate_count(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Количество мишеней в группе должно быть положительным.")
        return value


class _GroupMappingPayload(BaseModel):
    """Валидация словаря сопоставления target_id -> group через Pydantic v2."""

    model_config = ConfigDict(strict=True)

    mapping: dict[str, str]

    @field_validator("mapping")
    @classmethod
    def _validate_mapping(cls, value: dict[str, str]) -> dict[str, str]:
        normalized: dict[str, str] = {}
        for raw_target, raw_group in value.items():
            target_id = raw_target.strip()
            if not target_id:
                raise ValueError("Ключ target_id в group_mapping не должен быть пустым.")
            group_name = raw_group.strip()
            if not group_name:
                raise ValueError(
                    f"Имя группы для мишени '{target_id}' в group_mapping не должно быть пустым."
                )
            normalized[target_id] = group_name
        return normalized


def _validate_method(method: str) -> AggregationMethod:
    if not isinstance(method, str) or method not in _ALLOWED_METHODS:
        raise ValueError(
            f"Неподдерживаемый метод агрегации '{method}'. Допустимы: 'mean', 'max', 'sum'."
        )
    return method  # type: ignore[return-value]


def _extract_target_and_score(item: Any) -> tuple[str, float]:
    if isinstance(item, ScoredTarget):
        raw_id = item.target_id
        raw_score = item.score
    elif isinstance(item, Mapping):
        raw_id = item.get("target_id")
        raw_score = item.get("score")
    else:
        raise TypeError("Каждая запись должна быть ScoredTarget или отображением.")

    if not isinstance(raw_id, str) or not raw_id.strip():
        raise ValueError("Поле 'target_id' должно быть непустой строкой.")
    target_id = raw_id.strip()

    if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
        raise TypeError(f"Оценка 'score' для мишени '{target_id}' должна быть числом.")
    score = float(raw_score)
    if not math.isfinite(score):
        raise ValueError(f"Оценка 'score' для мишени '{target_id}' должна быть конечным числом.")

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
    """Агрегирует оценки мишеней по группам с валидацией Pydantic v2."""
    if not isinstance(group_mapping, Mapping):
        raise TypeError("Параметр 'group_mapping' должен быть словарём/отображением.")

    validated_method = _validate_method(method)
    if not isinstance(default_group, str) or not default_group.strip():
        raise ValueError("Параметр 'default_group' должен быть непустой строкой.")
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
            raise KeyError(f"Мишень '{target_id}' отсутствует в group_mapping.")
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