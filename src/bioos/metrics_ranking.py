from __future__ import annotations

import math
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


class FlatMetricRecordSchema(BaseModel):
    """Validates flat target record for normalization and ranking."""

    model_config = ConfigDict(strict=True, extra="allow")

    target: str

    @field_validator("target")
    @classmethod
    def _validate_target(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("The 'target' field should not be empty.")
        return cleaned


def _to_numeric_or_nan(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"Field '{field_name}' must be a number.")
    number = float(value)
    if math.isinf(number):
        raise ValueError(f"Field '{field_name}' must not be infinite.")
    return number


def _to_finite_float(value: Any, field_name: str) -> float:
    number = _to_numeric_or_nan(value, field_name)
    if math.isnan(number):
        raise ValueError(f"Field '{field_name}' must not be NaN.")
    return number


def _resolve_flat_metric(
    raw_val: Any,
    *,
    field_name: str,
    allow_missing: bool,
    missing_value: float,
) -> float:
    if raw_val is None:
        if not allow_missing:
            raise ValueError(f"Missing value (None) in field '{field_name}' is forbidden.")
        return missing_value

    num = _to_numeric_or_nan(raw_val, field_name)
    if math.isnan(num):
        if not allow_missing:
            raise ValueError(f"NaN value in the '{field_name}' field is forbidden.")
        return missing_value
    return num


def min_max_scale_metrics(
    records: list[dict[str, Any]],
    metric_keys: list[str],
    suffix: str = "_minmax",
    *,
    allow_missing: bool = False,
    missing_value: float = 0.0,
) -> list[dict[str, Any]]:
    if not records:
        return []
    if not metric_keys:
        raise ValueError("The list of metrics (metric_keys) must not be empty.")

    fallback = _to_finite_float(missing_value, "missing_value")
    parsed_records = [FlatMetricRecordSchema.model_validate(rec).model_dump() for rec in records]

    bounds: dict[str, tuple[float, float]] = {}
    for key in metric_keys:
        values = [
            _resolve_flat_metric(
                rec[key],
                field_name=key,
                allow_missing=allow_missing,
                missing_value=fallback,
            )
            for rec in parsed_records
        ]
        bounds[key] = (min(values), max(values))

    result: list[dict[str, Any]] = []
    for rec in parsed_records:
        new_rec = dict(rec)
        for key in metric_keys:
            lo, hi = bounds[key]
            val = _resolve_flat_metric(
                rec[key],
                field_name=key,
                allow_missing=allow_missing,
                missing_value=fallback,
            )
            new_rec[f"{key}{suffix}"] = 0.0 if hi == lo else (val - lo) / (hi - lo)
        result.append(new_rec)
    return result


def zscore_normalize_metrics(
    records: list[dict[str, Any]],
    metric_keys: list[str],
    suffix: str = "_zscore",
    *,
    allow_missing: bool = False,
    missing_value: float = 0.0,
) -> list[dict[str, Any]]:
    if not records:
        return []
    if not metric_keys:
        raise ValueError("The list of metrics (metric_keys) must not be empty.")

    fallback = _to_finite_float(missing_value, "missing_value")
    parsed_records = [FlatMetricRecordSchema.model_validate(rec).model_dump() for rec in records]

    stats: dict[str, tuple[float, float]] = {}
    n = len(parsed_records)
    for key in metric_keys:
        values = [
            _resolve_flat_metric(
                rec[key],
                field_name=key,
                allow_missing=allow_missing,
                missing_value=fallback,
            )
            for rec in parsed_records
        ]
        mean = sum(values) / n
        variance = sum((v - mean) ** 2 for v in values) / n
        stats[key] = (mean, math.sqrt(variance))

    result: list[dict[str, Any]] = []
    for rec in parsed_records:
        new_rec = dict(rec)
        for key in metric_keys:
            mean, std = stats[key]
            val = _resolve_flat_metric(
                rec[key],
                field_name=key,
                allow_missing=allow_missing,
                missing_value=fallback,
            )
            new_rec[f"{key}{suffix}"] = 0.0 if std == 0.0 else (val - mean) / std
        result.append(new_rec)
    return result


def rank_flat_records_by_weighted_metrics(
    records: list[dict[str, Any]],
    weights: dict[str, float],
    target_key: str = "target",
    *,
    allow_missing: bool = False,
    missing_value: float = 0.0,
) -> list[dict[str, Any]]:
    if not weights:
        raise ValueError("The weights dictionary (weights) must not be empty.")

    fallback = _to_finite_float(missing_value, "missing_value")
    validated_weights: dict[str, float] = {
        metric: _to_finite_float(raw_weight, f"weight:{metric}")
        for metric, raw_weight in weights.items()
    }

    scored: list[dict[str, Any]] = []
    for rec in records:
        raw_target = rec[target_key]
        if not isinstance(raw_target, str) or not raw_target.strip():
            raise ValueError(f"The '{target_key}' field should be a non-empty string.")
        target_name = raw_target.strip()

        score = sum(
            _resolve_flat_metric(
                rec[metric],
                field_name=metric,
                allow_missing=allow_missing,
                missing_value=fallback,
            )
            * weight
            for metric, weight in validated_weights.items()
        )
        new_rec = dict(rec)
        new_rec[target_key] = target_name
        new_rec["weighted_score"] = score
        scored.append(new_rec)

    scored.sort(key=lambda r: (-r["weighted_score"], r[target_key]))
    for idx, rec in enumerate(scored, start=1):
        rec["rank"] = idx
    return scored
