from dataclasses import FrozenInstanceError
import pytest

from hypothesis_engine_v0_1.evidence_batch import EvidenceItem, summarize_batch


def test_evidence_item_valid_and_frozen() -> None:
    item = EvidenceItem(source_id="STRING_DB", score=0.8, weight=1.5)
    assert item.source_id == "STRING_DB"
    assert item.score == pytest.approx(0.8)
    assert item.weight == pytest.approx(1.5)

    with pytest.raises(FrozenInstanceError):
        item.weight = 2.0  # type: ignore[misc]


def test_evidence_item_rejects_blank_source_id() -> None:
    with pytest.raises(ValueError, match="source_id"):
        EvidenceItem(source_id="   ", score=0.5)


@pytest.mark.parametrize("bad_weight", [0.0, -1.0, float("nan"), float("inf"), float("-inf")])
def test_evidence_item_rejects_invalid_weight(bad_weight: float) -> None:
    with pytest.raises(ValueError, match="weight"):
        EvidenceItem(source_id="GTEx", score=0.4, weight=bad_weight)


@pytest.mark.parametrize("bad_score", [float("nan"), float("inf"), float("-inf")])
def test_evidence_item_rejects_non_finite_score(bad_score: float) -> None:
    with pytest.raises(ValueError, match="score"):
        EvidenceItem(source_id="COSMIC", score=bad_score)


@pytest.mark.parametrize("bad_min_weight", [-0.1, float("nan"), float("inf"), float("-inf")])
def test_summarize_batch_rejects_invalid_min_weight(bad_min_weight: float) -> None:
    with pytest.raises(ValueError, match="min_weight"):
        summarize_batch([], min_weight=bad_min_weight)


def test_summarize_batch_handles_unmeasured_and_filtered_items() -> None:
    items = [
        EvidenceItem(source_id="LowWeight", score=1.0, weight=0.2),
        EvidenceItem(source_id="Unmeasured", score=None, weight=2.0),
    ]
    mean_score, count = summarize_batch(items, min_weight=0.5)
    assert mean_score is None
    assert count == 0


def test_summarize_batch_computes_weighted_mean() -> None:
    items = [
        EvidenceItem(source_id="SrcA", score=0.6, weight=1.0),
        EvidenceItem(source_id="SrcB", score=0.9, weight=3.0),
        EvidenceItem(source_id="Filtered", score=0.1, weight=0.1),
        EvidenceItem(source_id="Missing", score=None, weight=2.0),
    ]
    mean_score, count = summarize_batch(items, min_weight=0.5)
    assert count == 2
    assert mean_score == pytest.approx((0.6 * 1.0 + 0.9 * 3.0) / 4.0)