import math
import pytest
from pydantic import ValidationError

from bioos import GroupScoreSummary, PathwayFilterCriteria, filter_group_summaries


def _sample_summaries() -> list[GroupScoreSummary]:
    return [
        GroupScoreSummary(group="p53_signaling", score=1.8, target_count=3, targets=["TP53", "MDM2", "CDKN1A"]),
        GroupScoreSummary(group="nfkb_pathway", score=1.1, target_count=2, targets=["NFKB1", "RELA"]),
        GroupScoreSummary(group="apoptosis", score=0.4, target_count=1, targets=["BAX"]),
    ]


def test_filter_empty_and_thresholds():
    assert filter_group_summaries([]) == []
    assert filter_group_summaries([], min_score=0.5) == []

    by_score = filter_group_summaries(_sample_summaries(), min_score=1.0)
    assert [g.group for g in by_score] == ["p53_signaling", "nfkb_pathway"]
    assert math.isclose(by_score[0].score, 1.8)

    by_count = filter_group_summaries(_sample_summaries(), min_targets=2)
    assert [g.group for g in by_count] == ["p53_signaling", "nfkb_pathway"]

    combined = filter_group_summaries(_sample_summaries(), min_score=1.0, min_targets=3)
    assert [g.group for g in combined] == ["p53_signaling"]


def test_filter_include_exclude_and_mapping_input():
    included = filter_group_summaries(
        _sample_summaries(),
        include_groups=["apoptosis", "p53_signaling"],
    )
    assert [g.group for g in included] == ["p53_signaling", "apoptosis"]

    excluded = filter_group_summaries(
        _sample_summaries(),
        exclude_groups=["nfkb_pathway"],
    )
    assert [g.group for g in excluded] == ["p53_signaling", "apoptosis"]

    disjoint = filter_group_summaries(
        _sample_summaries(),
        include_groups=["p53_signaling", "nfkb_pathway"],
        exclude_groups=["apoptosis"],
    )
    assert [g.group for g in disjoint] == ["p53_signaling", "nfkb_pathway"]

    dict_rows = [
        {"group": "path_a", "score": 2.5, "target_count": 2},
        {"group": "path_null_targets", "targets": None, "score": 1.5, "target_count": 1},
        {"group": "path_b", "score": 0.2, "target_count": 1, "targets": ["G9"]},
    ]
    res_dicts = filter_group_summaries(dict_rows, min_score=1.0)
    assert len(res_dicts) == 2
    assert isinstance(res_dicts[0], GroupScoreSummary)
    assert res_dicts[0].targets == ["path_a"]
    assert res_dicts[1].targets == ["path_null_targets"]

    with pytest.raises(ValidationError):
        filter_group_summaries([{"group": "", "targets": None, "score": 1.0, "target_count": 1}], min_score=0.5)

    with pytest.raises(ValidationError):
        filter_group_summaries([{"group": None, "targets": None, "score": 1.0, "target_count": 1}], min_score=0.5)


def test_filter_validation_errors():
    with pytest.raises(TypeError):
        filter_group_summaries(_sample_summaries(), min_score=True)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        filter_group_summaries(_sample_summaries(), min_score=float("nan"))

    with pytest.raises(TypeError):
        filter_group_summaries(_sample_summaries(), min_targets=False)  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        filter_group_summaries(_sample_summaries(), min_targets=0)

    with pytest.raises(TypeError):
        filter_group_summaries(_sample_summaries(), include_groups="not_a_list")

    with pytest.raises(ValueError):
        filter_group_summaries(_sample_summaries(), include_groups=["  "])

    with pytest.raises(ValueError):
        filter_group_summaries(
            _sample_summaries(),
            include_groups=["p53_signaling"],
            exclude_groups=["p53_signaling"],
        )

    with pytest.raises(TypeError):
        filter_group_summaries(["invalid_summary"])  # type: ignore[list-item]

    with pytest.raises(ValidationError):
        PathwayFilterCriteria(min_score=float("inf"))