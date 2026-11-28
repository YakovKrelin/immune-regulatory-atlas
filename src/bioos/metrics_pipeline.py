from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from bioos.metrics_ranking import (
    min_max_scale_metrics,
    rank_flat_records_by_weighted_metrics,
    zscore_normalize_metrics,
)


def _coerce_finite_float(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"Параметр '{label}' должен быть числом.")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Параметр '{label}' должен быть конечным числом.")
    return number


def _normalize_key_tuple(keys: Iterable[str] | None, label: str) -> tuple[str, ...]:
    if keys is None:
        return ()
    if isinstance(keys, (str, bytes)) or not isinstance(keys, Iterable):
        raise TypeError(f"Параметр '{label}' должен быть итерируемой коллекцией строк.")

    normalized: list[str] = []
    seen: set[str] = set()
    for raw_key in keys:
        if not isinstance(raw_key, str) or not raw_key.strip():
            raise ValueError(f"Элемент '{label}' должен быть непустой строкой.")
        cleaned = raw_key.strip()
        if cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)
    return tuple(normalized)


class MetricsPipelineConfig(BaseModel):
    """Конфигурация конвейера нормализации и ранжирования плоских записей."""

    model_config = ConfigDict(strict=True)

    weights: dict[str, float]
    minmax_keys: tuple[str, ...] = ()
    zscore_keys: tuple[str, ...] = ()
    allow_missing: bool = False
    missing_value: float = 0.0
    top_n: int | None = None
    target_key: str = "target"

    @field_validator("weights")
    @classmethod
    def _validate_weights(cls, value: dict[str, float]) -> dict[str, float]:
        if not value:
            raise ValueError("Словарь весов (weights) не должен быть пустым.")
        validated: dict[str, float] = {}
        for metric, raw_w in value.items():
            if not isinstance(metric, str) or not metric.strip():
                raise ValueError("Имя метрики в 'weights' не должно быть пустым.")
            validated[metric.strip()] = _coerce_finite_float(raw_w, f"weight:{metric}")
        return validated

    @field_validator("missing_value")
    @classmethod
    def _validate_missing_value(cls, value: float) -> float:
        return _coerce_finite_float(value, "missing_value")

    @field_validator("top_n")
    @classmethod
    def _validate_top_n(cls, value: int | None) -> int | None:
        if value is not None and value <= 0:
            raise ValueError("Параметр 'top_n' должен быть положительным целым числом.")
        return value

    @field_validator("target_key")
    @classmethod
    def _validate_target_key(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Параметр 'target_key' не должен быть пустой строкой.")
        return cleaned

    @model_validator(mode="after")
    def _validate_disjoint_keys(self) -> MetricsPipelineConfig:
        overlap = set(self.minmax_keys) & set(self.zscore_keys)
        if overlap:
            overlap_str = ", ".join(sorted(overlap))
            raise ValueError(
                f"Метрики не могут одновременно входить в minmax_keys и zscore_keys: {overlap_str}."
            )
        return self


def score_and_rank_flat_targets(
    records: Iterable[Mapping[str, Any]],
    weights: Mapping[str, float | int],
    *,
    minmax_keys: Iterable[str] = (),
    zscore_keys: Iterable[str] = (),
    allow_missing: bool = False,
    missing_value: float | int = 0.0,
    top_n: int | None = None,
    target_key: str = "target",
) -> list[dict[str, Any]]:
    """Нормализует выбранные метрики и ранжирует плоские записи по взвешенной оценке."""
    if not isinstance(weights, Mapping):
        raise TypeError("Параметр 'weights' должен быть словарём/отображением.")
    if not isinstance(allow_missing, bool):
        raise TypeError("Параметр 'allow_missing' должен быть булевым значением.")
    if top_n is not None and (isinstance(top_n, bool) or not isinstance(top_n, int)):
        raise TypeError("Параметр 'top_n' должен быть целым числом или None.")

    coerced_weights: dict[str, float] = {}
    for metric, raw_w in weights.items():
        if not isinstance(metric, str) or not metric.strip():
            raise ValueError("Имя метрики в 'weights' не должно быть пустым.")
        coerced_weights[metric.strip()] = _coerce_finite_float(raw_w, f"weight:{metric}")

    coerced_missing = _coerce_finite_float(missing_value, "missing_value")
    norm_minmax = _normalize_key_tuple(minmax_keys, "minmax_keys")
    norm_zscore = _normalize_key_tuple(zscore_keys, "zscore_keys")

    config = MetricsPipelineConfig(
        weights=coerced_weights,
        minmax_keys=norm_minmax,
        zscore_keys=norm_zscore,
        allow_missing=allow_missing,
        missing_value=coerced_missing,
        top_n=top_n,
        target_key=target_key,
    )

    working = [dict(rec) for rec in records]
    if not working:
        return []

    if config.minmax_keys:
        working = min_max_scale_metrics(
            working,
            list(config.minmax_keys),
            allow_missing=config.allow_missing,
            missing_value=config.missing_value,
        )

    if config.zscore_keys:
        working = zscore_normalize_metrics(
            working,
            list(config.zscore_keys),
            allow_missing=config.allow_missing,
            missing_value=config.missing_value,
        )

    ranked = rank_flat_records_by_weighted_metrics(
        working,
        config.weights,
        target_key=config.target_key,
        allow_missing=config.allow_missing,
        missing_value=config.missing_value,
    )

    if config.top_n is not None:
        return ranked[: config.top_n]
    return ranked