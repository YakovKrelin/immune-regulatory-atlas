from __future__ import annotations



from collections.abc import Iterable, Mapping, Sequence

import math

import statistics

from typing import Any, Literal



from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator





def _require_non_empty_str(value: Any, label: str) -> str:

    if not isinstance(value, str):

        raise TypeError(f"Parameter '{label}' must be a string.")

    cleaned = value.strip()

    if not cleaned:

        raise ValueError(f"Parameter '{label}' must not be an empty string.")

    return cleaned





def _require_strict_pos_int(value: Any, label: str) -> int:

    if isinstance(value, bool) or not isinstance(value, int):

        raise TypeError(f"Parameter '{label}' must be an integer.")

    if value <= 0:

        raise ValueError(f"Parameter '{label}' must be a positive integer.")

    return value





def _require_finite_unit_float(value: float, label: str) -> float:

    if not math.isfinite(value) or value < 0.0 or value > 1.0:

        raise ValueError(f"The '{label}' parameter must be a finite number in the range [0.0, 1.0].")

    return value





def _require_finite_corr_float(value: float | None, label: str) -> float | None:

    if value is None:

        return None

    if not math.isfinite(value) or value < -1.0 or value > 1.0:

        raise ValueError(f"The '{label}' parameter must be a finite number in the range [-1.0, 1.0].")

    return value





class ConsistencyConfig(BaseModel):

    """Configuration for analysis of consistency and stability of rankings."""



    model_config = ConfigDict(strict=True)



    target_key: str = "target"

    rank_key: str = "rank"

    top_k_values: tuple[int, ...] = (10, 50, 100)

    missing_rank_policy: Literal["strict", "penalize"] = "strict"



    @field_validator("target_key", "rank_key")

    @classmethod

    def _validate_key_names(cls, value: str) -> str:

        return _require_non_empty_str(value, "key")



    @field_validator("top_k_values")

    @classmethod

    def _validate_top_k(cls, value: tuple[int, ...]) -> tuple[int, ...]:

        if not value:

            raise ValueError("The 'top_k_values' tuple should not be empty.")

        seen: set[int] = set()

        for item in value:

            pos_k = _require_strict_pos_int(item, "top_k")

            seen.add(pos_k)

        return tuple(sorted(seen))



    @model_validator(mode="after")

    def _validate_distinct_keys(self) -> ConsistencyConfig:

        if self.target_key == self.rank_key:

            raise ValueError("The 'target_key' and 'rank_key' parameters should be different.")

        return self





class TopKStabilityMetric(BaseModel):

    """Metrics of the intersection of the top K elements between two rankings."""



    model_config = ConfigDict(strict=True)



    k: int = Field(ge=1)

    jaccard: float

    overlap: float

    shared_count: int = Field(ge=0)



    @field_validator("jaccard", "overlap")

    @classmethod

    def _validate_ratio(cls, value: float) -> float:

        return _require_finite_unit_float(value, "ratio")





class PairwiseConsistencyResult(BaseModel):

    """Result of pairwise comparison of two rankings."""



    model_config = ConfigDict(strict=True)



    left_label: str

    right_label: str

    compared_targets: int = Field(ge=0)

    spearman_rho: float | None = None

    kendall_tau: float | None = None

    topk_metrics: list[TopKStabilityMetric]



    @field_validator("left_label", "right_label")

    @classmethod

    def _validate_labels(cls, value: str) -> str:

        return _require_non_empty_str(value, "label")



    @field_validator("spearman_rho", "kendall_tau")

    @classmethod

    def _validate_correlations(cls, value: float | None) -> float | None:

        return _require_finite_corr_float(value, "correlation")





class TargetStabilitySummary(BaseModel):

    """Summary of stability of individual targets over multiple runs."""



    model_config = ConfigDict(strict=True)



    target: str

    runs_present: int = Field(ge=1)

    mean_rank: float

    median_rank: float

    rank_iqr: float

    min_rank: int = Field(ge=1)

    max_rank: int = Field(ge=1)

    topk_inclusion_rate: dict[str, float]



    @field_validator("target")

    @classmethod

    def _validate_target(cls, value: str) -> str:

        return _require_non_empty_str(value, "target")



    @field_validator("mean_rank", "median_rank", "rank_iqr")

    @classmethod

    def _validate_non_negative_finite(cls, value: float) -> float:

        if not math.isfinite(value) or value < 0.0:

            raise ValueError("The rank statistic should be a finite non-negative number.")

        return value



    @field_validator("topk_inclusion_rate")

    @classmethod

    def _validate_rates(cls, value: dict[str, float]) -> dict[str, float]:

        for key, rate in value.items():

            _require_non_empty_str(key, "topk_key")

            _require_finite_unit_float(rate, f"topk_rate:{key}")

        return value



    @model_validator(mode="after")

    def _validate_rank_bounds(self) -> TargetStabilitySummary:

        if self.min_rank > self.max_rank:

            raise ValueError("The 'min_rank' parameter cannot exceed 'max_rank'.")

        return self





class MultiRunConsistencyReport(BaseModel):

    """Final report on consistency and stability across a series of runs."""



    model_config = ConfigDict(strict=True)



    run_labels: list[str]

    pairwise: list[PairwiseConsistencyResult]

    target_summaries: list[TargetStabilitySummary]



    @field_validator("run_labels")

    @classmethod

    def _validate_run_labels(cls, value: list[str]) -> list[str]:

        if len(value) < 2:

            raise ValueError("At least 2 runs are required for multi-run analysis.")
        cleaned_list: list[str] = []

        seen: set[str] = set()

        for raw_label in value:

            cleaned = _require_non_empty_str(raw_label, "run_label")

            if cleaned in seen:

                raise ValueError(f"Duplicate run label: '{cleaned}'.")

            seen.add(cleaned)

            cleaned_list.append(cleaned)

        return cleaned_list





def _extract_rank_map(

    records: Iterable[Mapping[str, Any]],

    config: ConsistencyConfig,

    run_label: str,

) -> dict[str, int]:

    if isinstance(records, (str, bytes)) or not isinstance(records, Iterable):

        raise TypeError(f"Run '{run_label}' must be an iterable collection of records.")



    rank_by_target: dict[str, int] = {}

    for row in records:

        if not isinstance(row, Mapping):

            raise TypeError(f"Each record in run '{run_label}' must be a representation.")
        if config.target_key not in row or config.rank_key not in row:

            raise KeyError(

f"The record in run '{run_label}' should contain keys '{config.target_key}' and '{config.rank_key}'."
            )

        target_name = _require_non_empty_str(row[config.target_key], config.target_key)

        if target_name in rank_by_target:

            raise ValueError(f"Duplicate target '{target_name}' in run '{run_label}'.")

        rank_val = _require_strict_pos_int(row[config.rank_key], config.rank_key)

        rank_by_target[target_name] = rank_val

    return rank_by_target





def _average_ranks(values: Sequence[float]) -> list[float]:

    indexed = sorted(enumerate(values), key=lambda pair: pair[1])

    ranks = [0.0] * len(values)

    idx = 0

    total = len(indexed)

    while idx < total:

        end = idx + 1

        while end < total and indexed[end][1] == indexed[idx][1]:

            end += 1

        avg_rank = (idx + 1 + end) / 2.0

        for pos in range(idx, end):

            ranks[indexed[pos][0]] = avg_rank

        idx = end

    return ranks





def _compute_spearman(left_ranks: Sequence[float], right_ranks: Sequence[float]) -> float | None:

    count = len(left_ranks)

    if count < 2:

        return None

    r_left = _average_ranks(left_ranks)

    r_right = _average_ranks(right_ranks)

    mean_l = statistics.fmean(r_left)

    mean_r = statistics.fmean(r_right)



    num = 0.0

    den_l = 0.0

    den_r = 0.0

    for a, b in zip(r_left, r_right):

        da = a - mean_l

        db = b - mean_r

        num += da * db

        den_l += da * da

        den_r += db * db



    denom = math.sqrt(den_l * den_r)

    if denom == 0.0:

        return 0.0

    return max(-1.0, min(1.0, num / denom))





def _classify_rank_pair(

    dl: float,

    dr: float,

) -> tuple[int, int, int, int]:

    if dl == 0.0 and dr == 0.0:

        return (0, 0, 0, 0)

    if dl == 0.0:

        return (0, 0, 1, 0)

    if dr == 0.0:

        return (0, 0, 0, 1)

    if dl * dr > 0.0:

        return (1, 0, 0, 0)

    return (0, 1, 0, 0)





def _compute_kendall_tau_b(left_ranks: Sequence[float], right_ranks: Sequence[float]) -> float | None:

    count = len(left_ranks)

    if count < 2:

        return None



    concordant = 0

    discordant = 0

    ties_left = 0

    ties_right = 0



    for i in range(count - 1):

        for j in range(i + 1, count):

            c_inc, d_inc, tl_inc, tr_inc = _classify_rank_pair(

                left_ranks[i] - left_ranks[j],

                right_ranks[i] - right_ranks[j],

            )

            concordant += c_inc

            discordant += d_inc

            ties_left += tl_inc

            ties_right += tr_inc



    denom_sq = (concordant + discordant + ties_left) * (concordant + discordant + ties_right)

    if denom_sq == 0:

        return 0.0

    return max(-1.0, min(1.0, (concordant - discordant) / math.sqrt(denom_sq)))





def _top_k_targets(rank_map: Mapping[str, int], k: int) -> set[str]:

    return {target for target, rank in rank_map.items() if rank <= k}





def _compute_topk_metrics(

    left_map: Mapping[str, int],

    right_map: Mapping[str, int],

    top_k_values: Sequence[int],

) -> list[TopKStabilityMetric]:

    metrics: list[TopKStabilityMetric] = []

    for k in top_k_values:

        set_l = _top_k_targets(left_map, k)

        set_r = _top_k_targets(right_map, k)

        inter = set_l & set_r

        union = set_l | set_r

        shared = len(inter)

        jaccard = (shared / len(union)) if union else 0.0

        denom = min(k, len(set_l), len(set_r))

        overlap = (shared / denom) if denom > 0 else 0.0

        metrics.append(

            TopKStabilityMetric(

                k=k,

                jaccard=jaccard,

                overlap=overlap,

                shared_count=shared,

            )

        )

    return metrics





def _penalty_rank(rank_map: Mapping[str, int]) -> float:

    return float((max(rank_map.values()) + 1) if rank_map else 1)





def _align_rank_pairs(

    left_map: Mapping[str, int],

    right_map: Mapping[str, int],

    policy: Literal["strict", "penalize"],

    left_label: str,

    right_label: str,

) -> tuple[list[float], list[float]]:

    keys_l = set(left_map.keys())

    keys_r = set(right_map.keys())

    if policy == "strict":

        if keys_l != keys_r:

            raise ValueError(

f"Sets of targets in '{left_label}' and '{right_label}' differ under the 'strict' policy."
            )

        ordered_keys = sorted(keys_l)

        return (

            [float(left_map[name]) for name in ordered_keys],

            [float(right_map[name]) for name in ordered_keys],

        )



    all_keys = sorted(keys_l | keys_r)

    penalty_l = _penalty_rank(left_map)

    penalty_r = _penalty_rank(right_map)

    return (

        [float(left_map.get(name, penalty_l)) for name in all_keys],

        [float(right_map.get(name, penalty_r)) for name in all_keys],

    )





def compare_two_rankings(

    left_records: Iterable[Mapping[str, Any]],

    right_records: Iterable[Mapping[str, Any]],

    *,

    left_label: str = "run_a",

    right_label: str = "run_b",

    config: ConsistencyConfig | None = None,

) -> PairwiseConsistencyResult:

    """Compares two rankings by Spearman/Kendall correlations and Top-K overlap."""

    cfg = config if config is not None else ConsistencyConfig()

    clean_left = _require_non_empty_str(left_label, "left_label")

    clean_right = _require_non_empty_str(right_label, "right_label")



    left_map = _extract_rank_map(left_records, cfg, clean_left)

    right_map = _extract_rank_map(right_records, cfg, clean_right)



    aligned_l, aligned_r = _align_rank_pairs(

        left_map,

        right_map,

        cfg.missing_rank_policy,

        clean_left,

        clean_right,

    )



    return PairwiseConsistencyResult(

        left_label=clean_left,

        right_label=clean_right,

        compared_targets=len(aligned_l),

        spearman_rho=_compute_spearman(aligned_l, aligned_r),

        kendall_tau=_compute_kendall_tau_b(aligned_l, aligned_r),

        topk_metrics=_compute_topk_metrics(left_map, right_map, cfg.top_k_values),

    )





def _compute_iqr(ranks: Sequence[int]) -> float:

    if len(ranks) < 2:

        return 0.0

    quantiles = statistics.quantiles(ranks, n=4, method="inclusive")

    return float(quantiles[2] - quantiles[0])





def _summarize_target(

    target_name: str,

    target_ranks: Mapping[str, int],

    total_runs: int,

    top_k_values: Sequence[int],

) -> TargetStabilitySummary:

    ordered_ranks = sorted(target_ranks.values())

    rates: dict[str, float] = {}

    for k in top_k_values:

        in_top_k = sum(1 for rank in ordered_ranks if rank <= k)

        rates[f"top_{k}"] = in_top_k / total_runs



    return TargetStabilitySummary(

        target=target_name,

        runs_present=len(ordered_ranks),

        mean_rank=float(statistics.fmean(ordered_ranks)),

        median_rank=float(statistics.median(ordered_ranks)),

        rank_iqr=_compute_iqr(ordered_ranks),

        min_rank=ordered_ranks[0],

        max_rank=ordered_ranks[-1],

        topk_inclusion_rate=rates,

    )





def summarize_ranking_stability(

    named_runs: Mapping[str, Iterable[Mapping[str, Any]]],

    *,

    config: ConsistencyConfig | None = None,

) -> MultiRunConsistencyReport:

    """Analyzes consistency and stability of rankings across multiple runs."""

    if not isinstance(named_runs, Mapping):

        raise TypeError("The 'named_runs' parameter must be a mapping {label: record}.")



    cfg = config if config is not None else ConsistencyConfig()

    labels = list(named_runs.keys())

    if len(labels) < 2:

        raise ValueError("At least 2 runs are required for stability analysis.")



    parsed_runs: dict[str, dict[str, int]] = {}

    for raw_label in labels:

        clean_label = _require_non_empty_str(raw_label, "run_label")

        parsed_runs[clean_label] = _extract_rank_map(named_runs[raw_label], cfg, clean_label)



    ordered_labels = list(parsed_runs.keys())

    pairwise: list[PairwiseConsistencyResult] = []

    for idx in range(len(ordered_labels)):

        for jdx in range(idx + 1, len(ordered_labels)):

            l_name = ordered_labels[idx]

            r_name = ordered_labels[jdx]

            pairwise.append(

                compare_two_rankings(

                    [{"target": k, "rank": v} for k, v in parsed_runs[l_name].items()],

                    [{"target": k, "rank": v} for k, v in parsed_runs[r_name].items()],

                    left_label=l_name,

                    right_label=r_name,

                    config=cfg,

                )

            )



    ranks_by_target: dict[str, dict[str, int]] = {}

    for run_name, rank_map in parsed_runs.items():

        for target_name, rank_val in rank_map.items():

            ranks_by_target.setdefault(target_name, {})[run_name] = rank_val



    total_runs = len(ordered_labels)

    summaries = [

        _summarize_target(target_name, t_ranks, total_runs, cfg.top_k_values)

        for target_name, t_ranks in ranks_by_target.items()

    ]



    anchor_key = f"top_{cfg.top_k_values[0]}"

    summaries.sort(

        key=lambda item: (

            -item.topk_inclusion_rate[anchor_key],

            item.median_rank,

            item.rank_iqr,

            item.target,

        )

    )



    return MultiRunConsistencyReport(

        run_labels=ordered_labels,

        pairwise=pairwise,

        target_summaries=summaries,

    )