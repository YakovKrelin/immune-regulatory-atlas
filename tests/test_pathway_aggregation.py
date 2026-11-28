import math
import pytest
from pydantic import ValidationError

from bioos import GroupScoreSummary, ScoredTarget, aggregate_scored_targets


def _sample_targets() -> list[ScoredTarget]:
    return [
        ScoredTarget(target_id="TP53", score=0.9, contributions={"m1": 0.9}),
        ScoredTarget(target_id="MDM2", score=0.5, contributions={"m1": 0.5}),
        ScoredTarget(target_id="IL6", score=0.7, contributions={"m1": 0.7}),
        ScoredTarget(target_id="ORPHAN", score=0.2, contributions={"m1": 0.2}),
    ]


def test_aggregate_empty_and_methods():
    mapping = {"TP53": "p53_pathway", "MDM2": "p53_pathway", "IL6": "cytokine_signaling"}

    assert aggregate_scored_targets([], mapping) == []

    mean_res = aggregate_scored_targets(_sample_targets(), mapping, method="mean")
    assert all(isinstance(item, GroupScoreSummary) for item in mean_res)
    by_group_mean = {item.group: item for item in mean_res}
    assert math.isclose(by_group_mean["p53_pathway"].score, 0.7)
    assert by_group_mean["p53_pathway"].targets == ["TP53", "MDM2"]
    assert by_group_mean["p53_pathway"].target_count == 2
    assert math.isclose(by_group_mean["cytokine_signaling"].score, 0.7)
    assert math.isclose(by_group_mean["unassigned"].score, 0.2)

    max_res = aggregate_scored_targets(
        _sample_targets(), mapping, method="max", default_group="other"
    )
    assert max_res[0].group == "p53_pathway"
    assert math.isclose(max_res[0].score, 0.9)
    assert max_res[-1].group == "other"

    sum_res = aggregate_scored_targets(_sample_targets(), mapping, method="sum")
    by_group_sum = {item.group: item for item in sum_res}
    assert math.isclose(by_group_sum["p53_pathway"].score, 1.4)
    assert math.isclose(by_group_sum["cytokine_signaling"].score, 0.7)


def test_aggregate_mapping_dict_input_and_strict_mode():
    dict_targets = [{"target_id": "G1", "score": 1.5}]
    res = aggregate_scored_targets(dict_targets, {"G1": "mod_a"})
    assert len(res) == 1
    assert res[0].group == "mod_a"
    assert math.isclose(res[0].score, 1.5)

    with pytest.raises(KeyError):
        aggregate_scored_targets(_sample_targets(), {"TP53": "p53"}, strict_mapping=True)


def test_aggregate_validation_errors():
    valid_targets = [ScoredTarget(target_id="G1", score=1.0, contributions={})]

    with pytest.raises(TypeError):
        aggregate_scored_targets(valid_targets, ["G1"])  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        aggregate_scored_targets(valid_targets, {"G1": "grp"}, method="median")  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        aggregate_scored_targets(valid_targets, {"G1": "grp"}, default_group="  ")

    with pytest.raises(ValidationError):
        aggregate_scored_targets(valid_targets, {"": "grp"})

    with pytest.raises(ValidationError):
        aggregate_scored_targets(valid_targets, {"G1": "  "})

    with pytest.raises(TypeError):
        aggregate_scored_targets(["bad_item"], {"G1": "grp"})  # type: ignore[list-item]

    with pytest.raises(ValueError):
        aggregate_scored_targets([{"target_id": "  ", "score": 1.0}], {"G1": "grp"})

    with pytest.raises(TypeError):
        aggregate_scored_targets([{"target_id": "G1", "score": True}], {"G1": "grp"})

    with pytest.raises(ValueError):
        aggregate_scored_targets([{"target_id": "G1", "score": float("nan")}], {"G1": "grp"})

    with pytest.raises(ValidationError):
        GroupScoreSummary(group="  ", score=1.0, target_count=1, targets=["G1"])

    with pytest.raises(ValidationError):
        GroupScoreSummary(group="grp", score=float("inf"), target_count=1, targets=["G1"])

    with pytest.raises(ValidationError):
        GroupScoreSummary(group="grp", score=1.0, target_count=0, targets=["G1"])