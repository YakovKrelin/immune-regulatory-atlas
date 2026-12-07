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

        raise TypeError(f"Parameter '{label}' must be a number.")

    number = float(value)

    if not math.isfinite(number):

        raise ValueError(f"Parameter '{label}' must be a finite number.")

    return number





def _normalize_key_tuple(keys: Iterable[str] | None, label: str) -> tuple[str, ...]:

    if keys is None:

        return ()

    if isinstance(keys, (str, bytes)) or not isinstance(keys, Iterable):

        raise TypeError(f"Parameter '{label}' must be an iterable collection of strings.")



    ordered: dict[str, None] = {}

    for item in keys:

        if not isinstance(item, str) or not item.strip():

            raise ValueError(f"Element '{label}' must be a non-empty string.")

        ordered[item.strip()] = None

    return tuple(ordered.keys())





def _normalize_weights_mapping(weights: Any) -> dict[str, float]:

    if not isinstance(weights, Mapping):

        raise TypeError("The 'weights' parameter must be a mapping.")

    parsed: dict[str, float] = {}

    for metric, raw_weight in weights.items():

        if not isinstance(metric, str) or not metric.strip():

            raise ValueError("The name in 'weights' should not be empty.")
        parsed[metric.strip()] = _coerce_finite_float(raw_weight, f"weight:{metric}")

    return parsed





class MetricsPipelineConfig(BaseModel):

    """Configuration for the normalization and weighted ranking pipeline of flat records."""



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

            raise ValueError("The 'weights' dictionary should not be empty.")

        validated: dict[str, float] = {}

        for metric, raw_weight in value.items():

            if not metric.strip():

                raise ValueError("The name of the metric in 'weights' should not be empty.")

            validated[metric.strip()] = _coerce_finite_float(raw_weight, f"weight:{metric}")

        return validated



    @field_validator("missing_value")

    @classmethod

    def _validate_missing_value(cls, value: float) -> float:

        return _coerce_finite_float(value, "missing_value")



    @field_validator("top_n")

    @classmethod

    def _validate_top_n(cls, value: int | None) -> int | None:

        if value is not None and value <= 0:

            raise ValueError("The 'top_n' parameter should be a positive integer.")

        return value



    @field_validator("target_key")

    @classmethod

    def _validate_target_key(cls, value: str) -> str:

        cleaned = value.strip()

        if not cleaned:

            raise ValueError("The 'target_key' parameter should not be an empty string.")

        return cleaned



    @model_validator(mode="after")

    def _validate_disjoint_keys(self) -> MetricsPipelineConfig:

        overlap = set(self.minmax_keys) & set(self.zscore_keys)

        if overlap:

            names = ", ".join(sorted(overlap))

            raise ValueError(

f"Metrics cannot simultaneously be in both minmax_keys and zscore_keys: {names}."
            )

        return self





def _scale_records(rows: list[dict[str, Any]], config: MetricsPipelineConfig) -> list[dict[str, Any]]:

    data = rows

    if config.minmax_keys:

        data = min_max_scale_metrics(

            data,

            list(config.minmax_keys),

            allow_missing=config.allow_missing,

            missing_value=config.missing_value,

        )

    if config.zscore_keys:

        data = zscore_normalize_metrics(

            data,

            list(config.zscore_keys),

            allow_missing=config.allow_missing,

            missing_value=config.missing_value,

        )

    return data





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

    """Normalizes metrics and ranks flat records by a weighted score."""

    if not isinstance(allow_missing, bool):

        raise TypeError("The 'allow_missing' parameter must be a boolean value.")

    if top_n is not None and (isinstance(top_n, bool) or not isinstance(top_n, int)):

        raise TypeError("The 'top_n' parameter must be an integer or None.")



    config = MetricsPipelineConfig(

        weights=_normalize_weights_mapping(weights),

        minmax_keys=_normalize_key_tuple(minmax_keys, "minmax_keys"),

        zscore_keys=_normalize_key_tuple(zscore_keys, "zscore_keys"),

        allow_missing=allow_missing,

        missing_value=_coerce_finite_float(missing_value, "missing_value"),

        top_n=top_n,

        target_key=target_key,

    )



    items = [dict(rec) for rec in records]

    if not items:

        return []



    scaled = _scale_records(items, config)

    ranked = rank_flat_records_by_weighted_metrics(

        scaled,

        config.weights,

        target_key=config.target_key,

        allow_missing=config.allow_missing,

        missing_value=config.missing_value,

    )

    if config.top_n is None:

        return ranked

    return ranked[: config.top_n]