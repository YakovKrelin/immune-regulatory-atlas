import math
import pytest
from pydantic import ValidationError

from bioos.ranking_consistency import (
    ConsistencyConfig,
    MultiRunConsistencyReport,
    PairwiseConsistencyResult,
    TargetStabilitySummary,
    TopKStabilityMetric,
    _require_non_empty_str,
    _require_strict_pos_int,
    compare_two_rankings,
    summarize_ranking_stability,
)


def test_pairwise_identical_and_reversed_rankings():
    left = [
        {"target": "GENE1", "rank": 1},
        {"target": "GENE2", "rank": 2},
        {"target": "GENE3", "rank": 3},
        {"target": "GENE4", "rank": 4},
    ]
    right_same = [dict(row) for row in left]
    cfg = ConsistencyConfig(top_k_values=(2, 4))

    res_same = compare_two_rankings(left, right_same, left_label="base", right_label="copy", config=cfg)
    assert isinstance(res_same, PairwiseConsistencyResult)
    assert res_same.compared_targets == 4
    assert math.isclose(res_same.spearman_rho, 1.0)
    assert math.isclose(res_same.kendall_tau, 1.0)
    assert len(res_same.topk_metrics) == 2
    assert math.isclose(res_same.topk_metrics[0].jaccard, 1.0)
    assert math.isclose(res_same.topk_metrics[0].overlap, 1.0)
    assert res_same.topk_metrics[0].shared_count == 2

    right_rev = [
        {"target": "GENE1", "rank": 4},
        {"target": "GENE2", "rank": 3},
        {"target": "GENE3", "rank": 2},
        {"target": "GENE4", "rank": 1},
    ]
    res_rev = compare_two_rankings(left, right_rev, config=cfg)
    assert math.isclose(res_rev.spearman_rho, -1.0)
    assert math.isclose(res_rev.kendall_tau, -1.0)
    assert res_rev.topk_metrics[0].shared_count == 0
    assert math.isclose(res_rev.topk_metrics[0].jaccard, 0.0)
    assert math.isclose(res_rev.topk_metrics[0].overlap, 0.0)


def test_pairwise_ties_edge_cases_and_penalize_policy():
    left_ties = [
        {"target": "A", "rank": 1},
        {"target": "B", "rank": 1},
        {"target": "C", "rank": 3},
        {"target": "D", "rank": 4},
    ]
    right_ties = [
        {"target": "A", "rank": 1},
        {"target": "B", "rank": 2},
        {"target": "C", "rank": 2},
        {"target": "D", "rank": 4},
    ]
    res_ties = compare_two_rankings(left_ties, right_ties, config=ConsistencyConfig(top_k_values=(1, 3)))
    assert res_ties.spearman_rho is not None
    assert res_ties.kendall_tau is not None

    const_a = [{"target": "X", "rank": 1}, {"target": "Y", "rank": 1}]
    const_b = [{"target": "X", "rank": 2}, {"target": "Y", "rank": 2}]
    res_const = compare_two_rankings(const_a, const_b, config=ConsistencyConfig(top_k_values=(1,)))
    assert res_const.spearman_rho == 0.0
    assert res_const.kendall_tau == 0.0

    single_a = [{"target": "X", "rank": 1}]
    single_b = [{"target": "X", "rank": 1}]
    res_single = compare_two_rankings(single_a, single_b, config=ConsistencyConfig(top_k_values=(1,)))
    assert res_single.spearman_rho is None
    assert res_single.kendall_tau is None

    res_empty = compare_two_rankings([], [], config=ConsistencyConfig(top_k_values=(2,)))
    assert res_empty.compared_targets == 0
    assert res_empty.topk_metrics[0].jaccard == 0.0
    assert res_empty.topk_metrics[0].overlap == 0.0

    run_left = [{"target": "T1", "rank": 1}, {"target": "T2", "rank": 2}]
    run_right = [{"target": "T1", "rank": 1}, {"target": "T3", "rank": 2}]
    with pytest.raises(ValueError):
        compare_two_rankings(run_left, run_right, config=ConsistencyConfig(missing_rank_policy="strict", top_k_values=(1,)))

    res_penalize = compare_two_rankings(
        run_left,
        run_right,
        config=ConsistencyConfig(missing_rank_policy="penalize", top_k_values=(2,)),
    )
    assert res_penalize.compared_targets == 3
    assert res_penalize.spearman_rho is not None

    res_empty_right = compare_two_rankings(
        run_left,
        [],
        config=ConsistencyConfig(missing_rank_policy="penalize", top_k_values=(1,)),
    )
    assert res_empty_right.compared_targets == 2
    assert res_empty_right.kendall_tau == 0.0


def test_multirun_stability_summary():
    runs = {
        "minmax_run": [
            {"target": "TP53", "rank": 1},
            {"target": "AKT1", "rank": 2},
            {"target": "MTOR", "rank": 3},
        ],
        "zscore_run": [
            {"target": "TP53", "rank": 2},
            {"target": "AKT1", "rank": 1},
            {"target": "UNIQUE_Z", "rank": 1},
        ],
        "weighted_run": [
            {"target": "TP53", "rank": 1},
            {"target": "AKT1", "rank": 3},
            {"target": "MTOR", "rank": 2},
        ],
    }
    report = summarize_ranking_stability(
        runs,
        config=ConsistencyConfig(missing_rank_policy="penalize", top_k_values=(2,)),
    )
    assert isinstance(report, MultiRunConsistencyReport)
    assert report.run_labels == ["minmax_run", "zscore_run", "weighted_run"]
    assert len(report.pairwise) == 3
    assert len(report.target_summaries) == 4

    unique_z = next(item for item in report.target_summaries if item.target == "UNIQUE_Z")
    assert unique_z.runs_present == 1
    assert unique_z.rank_iqr == 0.0

    tp53 = next(item for item in report.target_summaries if item.target == "TP53")
    assert isinstance(tp53, TargetStabilitySummary)
    assert tp53.runs_present == 3
    assert tp53.min_rank == 1
    assert tp53.max_rank == 2
    assert math.isclose(tp53.median_rank, 1.0)
    assert tp53.rank_iqr >= 0.0
    assert math.isclose(tp53.topk_inclusion_rate["top_2"], 1.0)


def test_validation_and_error_branches():
    with pytest.raises(TypeError):
        _require_non_empty_str(None, "field")

    with pytest.raises(ValueError):
        _require_non_empty_str("   ", "field")

    with pytest.raises(TypeError):
        _require_strict_pos_int(False, "count")

    with pytest.raises(ValueError):
        _require_strict_pos_int(0, "count")

    with pytest.raises(ValidationError):
        ConsistencyConfig(target_key=123)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        ConsistencyConfig(target_key="   ")

    with pytest.raises(ValueError):
        ConsistencyConfig(target_key="same", rank_key="same")

    with pytest.raises(ValueError):
        ConsistencyConfig(top_k_values=())

    with pytest.raises(ValidationError):
        ConsistencyConfig(top_k_values=(True,))  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        ConsistencyConfig(top_k_values=(0,))

    with pytest.raises(ValidationError):
        TopKStabilityMetric(k=1, jaccard=1.5, overlap=0.5, shared_count=1)

    with pytest.raises(ValidationError):
        PairwiseConsistencyResult(
            left_label="a",
            right_label="b",
            compared_targets=2,
            spearman_rho=float("nan"),
            kendall_tau=0.0,
            topk_metrics=[],
        )

    with pytest.raises(ValidationError):
        TargetStabilitySummary(
            target="G1",
            runs_present=2,
            mean_rank=-1.0,
            median_rank=1.0,
            rank_iqr=0.0,
            min_rank=1,
            max_rank=2,
            topk_inclusion_rate={"top_1": 0.5},
        )

    with pytest.raises(ValidationError):
        TargetStabilitySummary(
            target="G1",
            runs_present=2,
            mean_rank=1.5,
            median_rank=1.5,
            rank_iqr=0.5,
            min_rank=3,
            max_rank=1,
            topk_inclusion_rate={"top_1": 0.5},
        )

    with pytest.raises(ValidationError):
        MultiRunConsistencyReport(run_labels=["only_one"], pairwise=[], target_summaries=[])

    with pytest.raises(ValidationError):
        MultiRunConsistencyReport(run_labels=["dup", "dup"], pairwise=[], target_summaries=[])

    with pytest.raises(TypeError):
        compare_two_rankings("not_iterable", [])

    with pytest.raises(TypeError):
        compare_two_rankings(["not_mapping"], [])  # type: ignore[list-item]

    with pytest.raises(KeyError):
        compare_two_rankings([{"target": "G1"}], [])

    with pytest.raises(ValueError):
        compare_two_rankings(
            [{"target": "G1", "rank": 1}, {"target": "G1", "rank": 2}],
            [],
        )

    with pytest.raises(TypeError):
        summarize_ranking_stability(["not_a_mapping"])  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        summarize_ranking_stability({"single": [{"target": "G1", "rank": 1}]})