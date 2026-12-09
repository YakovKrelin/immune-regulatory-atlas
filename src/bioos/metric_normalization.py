from __future__ import annotations

from collections.abc import Iterable, Mapping
import math

def _extract_finite_number(value: object, target_id: str, metric: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(
            f"The value of the metric '{metric}' for the target '{target_id}' must be a number.")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(
            f"The value of the metric '{metric}' for the target '{target_id}' must be a finite number.")
    return number

def _prepare_records_and_metrics(
    records: Iterable[Mapping[str, object]],
    metrics: Iterable[str] | None,
) -> tuple[list[tuple[str, dict[str, object]]], list[str]]:
    prepared: list[tuple[str, dict[str, object]]] = []
    for item in records:
        raw_id = item.get("target_id")
        if not isinstance(raw_id, str) or not raw_id.strip():
            raise ValueError("Each record must contain a non-empty string 'target_id'.")
        target_id = raw_id.strip()

        raw_metrics = item.get("metrics")
        if not isinstance(raw_metrics, Mapping) or not raw_metrics:
            raise ValueError(f"The 'metrics' field for target '{target_id}' should be a non-empty dictionary.")
        prepared.append((target_id, dict(raw_metrics)))

    if not prepared:
        return [], []

    if metrics is None:
        target_metrics = list(prepared[0][1].keys())
    else:
        target_metrics = list(metrics)

    if not target_metrics:
        raise ValueError("The list of metrics for normalization must not be empty.")

    return prepared, target_metrics

def min_max_scale_metrics(
    records: Iterable[Mapping[str, object]],
    metrics: Iterable[str] | None = None,
    *,
    feature_range: tuple[float, float] = (0.0, 1.0),
    degenerate_value: float = 0.0,
) -> list[dict[str, object]]:
    """Scales the specified metrics for records to the feature_range = (low, high) interval."""
    if len(feature_range) != 2:
        raise ValueError("The feature_range parameter should contain exactly two values (low, high).")

    low = _extract_finite_number(feature_range[0], "<range>", "low")
    high = _extract_finite_number(feature_range[1], "<range>", "high")
    if low >= high:
        raise ValueError("The lower bound of feature_range must be less than the upper bound.")

    fallback = _extract_finite_number(degenerate_value, "<degenerate>", "degenerate_value")
    prepared, target_metrics = _prepare_records_and_metrics(records, metrics)
    if not prepared:
        return []

    metric_values: dict[str, list[float]] = {m: [] for m in target_metrics}
    for target_id, raw_metrics in prepared:
        for metric in target_metrics:
            if metric not in raw_metrics:
                raise KeyError(f"Metric '{metric}' is missing for target '{target_id}'.")
            metric_values[metric].append(
                _extract_finite_number(raw_metrics[metric], target_id, metric)
            )

    bounds: dict[str, tuple[float, float]] = {
        metric: (min(vals), max(vals)) for metric, vals in metric_values.items()
    }
    span_out = high - low

    result: list[dict[str, object]] = []
    for target_id, raw_metrics in prepared:
        updated_metrics = dict(raw_metrics)
        for metric in target_metrics:
            min_val, max_val = bounds[metric]
            span_in = max_val - min_val
            if span_in == 0.0:
                updated_metrics[metric] = fallback
            else:
                scaled = (updated_metrics[metric] - min_val) / span_in
                updated_metrics[metric] = low + scaled * span_out
        result.append({"target_id": target_id, "metrics": updated_metrics})

    return result

def zscore_normalize_metrics(
    records: Iterable[Mapping[str, object]],
    metrics: Iterable[str] | None = None,
    *,
    zero_std_value: float = 0.0,
) -> list[dict[str, object]]:
    """Standardizes specified metrics by the formula (x - mean) / std."""
    fallback = _extract_finite_number(zero_std_value, "<zero_std>", "zero_std_value")
    prepared, target_metrics = _prepare_records_and_metrics(records, metrics)
    if not prepared:
        return []

    count = len(prepared)
    metric_values: dict[str, list[float]] = {m: [] for m in target_metrics}
    for target_id, raw_metrics in prepared:
        for metric in target_metrics:
            if metric not in raw_metrics:
                raise KeyError(f"Metric '{metric}' is missing for target '{target_id}'.")
            metric_values[metric].append(
                _extract_finite_number(raw_metrics[metric], target_id, metric)
            )

    stats: dict[str, tuple[float, float]] = {}
    for metric, vals in metric_values.items():
        mean_val = sum(vals) / count
        variance = sum((v - mean_val) ** 2 for v in vals) / count
        stats[metric] = (mean_val, math.sqrt(variance))

    result: list[dict[str, object]] = []
    for target_id, raw_metrics in prepared:
        updated_metrics = dict(raw_metrics)
        for metric in target_metrics:
            mean_val, std_val = stats[metric]
            if std_val == 0.0:
                updated_metrics[metric] = fallback
            else:
                updated_metrics[metric] = (updated_metrics[metric] - mean_val) / std_val
        result.append({"target_id": target_id, "metrics": updated_metrics})

    return result
