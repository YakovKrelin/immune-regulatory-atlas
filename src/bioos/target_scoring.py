from __future__ import annotations



from collections.abc import Iterable, Mapping

from dataclasses import dataclass

import math

from typing import Any



from pydantic import BaseModel, ConfigDict, field_validator





@dataclass(frozen=True)

class ScoredTarget:

    """Result of the evaluation and ranking of a single target."""



    target_id: str

    score: float

    contributions: dict[str, float]





class WeightsSchema(BaseModel):

    """Validates positive finite metric weights through Pydantic v2."""



    model_config = ConfigDict(strict=True)



    weights: dict[str, float | int]



    @field_validator("weights")

    @classmethod

    def _validate_weights(cls, value: dict[str, float | int]) -> dict[str, float]:

        if not value:

            raise ValueError("The 'weights' dictionary should not be empty.")



        validated: dict[str, float] = {}

        total_weight = 0.0

        for metric, raw_weight in value.items():

            if isinstance(raw_weight, bool):

                raise TypeError(f"The weight of the metric '{metric}' cannot be a boolean value.")

            weight = float(raw_weight)

            if not math.isfinite(weight) or weight <= 0.0:

                raise ValueError(

f"The weight of the metric '{metric}' must be a positive finite number."
                )

            validated[metric] = weight

            total_weight += weight



        return {metric: weight / total_weight for metric, weight in validated.items()}





class TargetRecordSchema(BaseModel):

    """Strict schema for a single target record supporting None/NaN input."""



    model_config = ConfigDict(strict=True)



    target_id: str

    metrics: dict[str, float | int | None]



    @field_validator("target_id")

    @classmethod

    def _validate_target_id(cls, value: str) -> str:

        cleaned = value.strip()

        if not cleaned:

            raise ValueError("The 'target_id' field should not be empty.")

        return cleaned



    @field_validator("metrics")

    @classmethod

    def _validate_metrics(

        cls, value: dict[str, float | int | None]

    ) -> dict[str, float | int | None]:

        if not value:

            raise ValueError("The 'metrics' field should not be an empty dictionary.")

        for metric, raw_val in value.items():

            if isinstance(raw_val, bool):

                raise TypeError(f"The value of the metric '{metric}' cannot be a boolean value.")

            if raw_val is not None and math.isinf(float(raw_val)):

                raise ValueError(f"The value of the metric '{metric}' should not be infinite.")

        return value





def _coerce_numeric_or_nan(value: Any, label: str) -> float:

    if isinstance(value, bool) or not isinstance(value, (int, float)):

        raise TypeError(f"The value '{label}' must be a number.")

    number = float(value)

    if math.isinf(number):

        raise ValueError(f"The value '{label}' must not be infinite.")

    return number





def _coerce_finite_float(value: Any, label: str) -> float:

    number = _coerce_numeric_or_nan(value, label)

    if math.isnan(number):

        raise ValueError(f"The value '{label}' must not be NaN.")

    return number





def _resolve_metric_value(

    raw_val: Any,

    *,

    target_id: str,

    metric: str,

    baseline: float,

    allow_missing: bool,

    missing_replacement: float | None,

) -> float:

    if raw_val is None:

        if not allow_missing:

            raise ValueError(

f"Missing value (None) for metric '{metric}' for target '{target_id}' is prohibited."
            )

        return baseline if missing_replacement is None else missing_replacement



    val = _coerce_numeric_or_nan(raw_val, f"{target_id}.{metric}")

    if math.isnan(val):

        if not allow_missing:

            raise ValueError(

f"The value of NaN for metric '{metric}' for target '{target_id}' is forbidden."
            )

        return baseline if missing_replacement is None else missing_replacement

    return val





def rank_targets_by_weighted_metrics(

    targets: Iterable[Mapping[str, Any]],

    weights: Mapping[str, float | int],

    *,

    default_metric_value: float = 0.0,

    allow_missing: bool = False,

    missing_replacement: float | None = None,

) -> list[ScoredTarget]:

    """Ranks targets by weighted metrics with Pydantic v2 validation and support for None/NaN."""

    if not isinstance(weights, Mapping):

        raise TypeError("The 'weights' parameter must be a dictionary/mapping.")



    validated_weights = WeightsSchema(weights=dict(weights)).weights

    baseline = _coerce_finite_float(default_metric_value, "default_metric_value")

    replacement = (

        None

        if missing_replacement is None

        else _coerce_finite_float(missing_replacement, "missing_replacement")

    )



    target_list = list(targets)

    if not target_list:

        return []



    scored: list[ScoredTarget] = []

    for item in target_list:

        if not isinstance(item, Mapping):

            raise TypeError("Each target entry must be a dictionary/mapping.")


        parsed = TargetRecordSchema(

            target_id=item.get("target_id"),  # type: ignore[arg-type]

            metrics=item.get("metrics"),  # type: ignore[arg-type]

        )



        contributions: dict[str, float] = {}

        total_score = 0.0

        for metric, norm_weight in validated_weights.items():

            raw_val = parsed.metrics.get(metric, baseline)

            val = _resolve_metric_value(

                raw_val,

                target_id=parsed.target_id,

                metric=metric,

                baseline=baseline,

                allow_missing=allow_missing,

                missing_replacement=replacement,

            )

            contrib = norm_weight * val

            contributions[metric] = contrib

            total_score += contrib



        scored.append(

            ScoredTarget(

                target_id=parsed.target_id,

                score=total_score,

                contributions=contributions,

            )

        )



    scored.sort(key=lambda entry: (-entry.score, entry.target_id))

    return scored





def prioritize_records(

    records: Iterable[Mapping[str, Any]],

    weights: Mapping[str, float | int],

    *,

    min_score: float | None = None,

    default_metric_value: float = 0.0,

    allow_missing: bool = False,

    missing_replacement: float | None = None,

) -> list[ScoredTarget]:

    """Ranks records and, if min_score is set, leaves only targets with score >= min_score."""

    ranked = rank_targets_by_weighted_metrics(

        records,

        weights,

        default_metric_value=default_metric_value,

        allow_missing=allow_missing,

        missing_replacement=missing_replacement,

    )

    if min_score is None:

        return ranked



    threshold = _coerce_finite_float(min_score, "min_score")

    return [entry for entry in ranked if entry.score >= threshold]