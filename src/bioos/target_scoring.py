from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ScoredTarget:
    """Результат оценки и ранжирования одной мишени."""

    target_id: str
    score: float
    contributions: dict[str, float]


def _validate_weights(weights: Mapping[str, float]) -> dict[str, float]:
    if not weights:
        raise ValueError("Словарь весов (weights) не должен быть пустым.")

    validated: dict[str, float] = {}
    total_weight = 0.0

    for metric, raw_weight in weights.items():
        if isinstance(raw_weight, bool) or not isinstance(raw_weight, (int, float)):
            raise TypeError(f"Вес метрики '{metric}' должен быть числом.")
        weight = float(raw_weight)
        if not math.isfinite(weight) or weight <= 0.0:
            raise ValueError(f"Вес метрики '{metric}' должен быть конечным положительным числом.")
        validated[metric] = weight
        total_weight += weight

    return {metric: weight / total_weight for metric, weight in validated.items()}


def _extract_finite_float(value: object, target_id: str, metric: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(
            f"Значение метрики '{metric}' для мишени '{target_id}' должно быть числом."
        )
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(
            f"Значение метрики '{metric}' для мишени '{target_id}' должно быть конечным числом."
        )
    return number


def rank_targets_by_weighted_metrics(
    targets: Iterable[Mapping[str, object]],
    weights: Mapping[str, float],
    *,
    default_metric_value: float = 0.0,
) -> list[ScoredTarget]:
    """Ранжирует мишени по взвешенным метрикам с нормализацией весов до суммы 1.0."""
    normalized_weights = _validate_weights(weights)
    baseline = _extract_finite_float(default_metric_value, "<default>", "default_metric_value")

    target_list = list(targets)
    if not target_list:
        return []

    scored: list[ScoredTarget] = []
    for item in target_list:
        raw_id = item.get("target_id")
        if not isinstance(raw_id, str) or not raw_id.strip():
            raise ValueError("Каждая мишень должна содержать непустой строковый 'target_id'.")
        target_id = raw_id.strip()

        raw_metrics = item.get("metrics")
        if not isinstance(raw_metrics, Mapping) or not raw_metrics:
            raise ValueError(f"Поле 'metrics' для мишени '{target_id}' должно быть непустым словарём.")

        contributions: dict[str, float] = {}
        total_score = 0.0
        for metric, norm_weight in normalized_weights.items():
            raw_val = raw_metrics.get(metric, baseline)
            val = _extract_finite_float(raw_val, target_id, metric)
            contrib = norm_weight * val
            contributions[metric] = contrib
            total_score += contrib

        scored.append(
            ScoredTarget(
                target_id=target_id,
                score=total_score,
                contributions=contributions,
            )
        )

    scored.sort(key=lambda entry: (-entry.score, entry.target_id))
    return scored


def prioritize_records(
    records: Iterable[Mapping[str, object]],
    weights: Mapping[str, float],
    *,
    min_score: float | None = None,
    default_metric_value: float = 0.0,
) -> list[ScoredTarget]:
    """Ранжирует записи и при заданном min_score оставляет только мишени с score >= min_score."""
    ranked = rank_targets_by_weighted_metrics(
        records,
        weights,
        default_metric_value=default_metric_value,
    )
    if min_score is None:
        return ranked

    threshold = _extract_finite_float(min_score, "<filter>", "min_score")
    return [entry for entry in ranked if entry.score >= threshold]
