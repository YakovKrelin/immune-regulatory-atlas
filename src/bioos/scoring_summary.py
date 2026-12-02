from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator

from bioos.target_scoring import ScoredTarget


class ScoringSummary(BaseModel):
    """Сводная статистика по списку оценок мишеней."""

    model_config = ConfigDict(strict=True)

    count: int
    top_n_applied: int | None
    min_score: float | None
    max_score: float | None
    mean_score: float | None

    @field_validator("count")
    @classmethod
    def _validate_count(cls, value: int) -> int:
        if value < 0:
            raise ValueError("Поле 'count' не может быть отрицательным.")
        return value

    @field_validator("top_n_applied")
    @classmethod
    def _validate_top_n(cls, value: int | None) -> int | None:
        if value is not None and value <= 0:
            raise ValueError("Поле 'top_n_applied' должно быть положительным числом.")
        return value

    @field_validator("min_score", "max_score", "mean_score")
    @classmethod
    def _validate_optional_score(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Значение оценки должно быть конечным числом.")
        return value


def _validate_top_n_arg(top_n: int | None) -> int | None:
    if top_n is None:
        return None
    if isinstance(top_n, bool) or not isinstance(top_n, int):
        raise TypeError("Параметр 'top_n' должен быть целым числом или None.")
    if top_n <= 0:
        raise ValueError("Параметр 'top_n' должен быть положительным числом.")
    return top_n


def _coerce_finite_score(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"Значение '{label}' должно быть числом.")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Значение '{label}' должно быть конечным числом.")
    return number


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
        raise TypeError("Каждая запись должна быть ScoredTarget или отображением.")

    if not isinstance(raw_id, str) or not raw_id.strip():
        raise ValueError("Поле 'target_id' должно быть непустой строкой.")
    target_id = raw_id.strip()

    score = _coerce_finite_score(raw_score, f"{target_id}.score")

    if not isinstance(raw_contribs, Mapping):
        raise TypeError(f"Поле 'contributions' для '{target_id}' должно быть отображением.")

    contributions: dict[str, float] = {}
    for metric_name, raw_val in raw_contribs.items():
        if not isinstance(metric_name, str) or not metric_name.strip():
            raise ValueError(f"Имя метрики в 'contributions' для '{target_id}' не должно быть пустым.")
        contributions[metric_name.strip()] = _coerce_finite_score(
            raw_val, f"{target_id}.{metric_name.strip()}"
        )

    return target_id, score, contributions


def summarize_target_scores(
    targets: Iterable[ScoredTarget | Mapping[str, Any]],
    *,
    top_n: int | None = None,
) -> ScoringSummary:
    """Возвращает сводку оценок мишеней (с опциональным ограничением top_n)."""
    validated_top_n = _validate_top_n_arg(top_n)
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
    )


def flatten_scored_targets(
    targets: Iterable[ScoredTarget | Mapping[str, Any]],
    *,
    contribution_prefix: str = "contrib_",
) -> list[dict[str, Any]]:
    """Преобразует записи ScoredTarget (или словари) в плоские словари для отчётов."""
    if not isinstance(contribution_prefix, str) or not contribution_prefix.strip():
        raise ValueError("Параметр 'contribution_prefix' должен быть непустой строкой.")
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