import pytest

from hypothesis_engine_v0_1.evidence_record import EvidenceRecord
from hypothesis_engine_v0_1.hypothesis_evaluator import evaluate_hypothesis_support


def test_hypothesis_evaluator_negative_threshold_raises() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        evaluate_hypothesis_support([], min_support_threshold=-0.01)


def test_hypothesis_evaluator_empty_iterable_default_threshold() -> None:
    score, passed = evaluate_hypothesis_support([])
    assert score == pytest.approx(0.0)
    assert passed is True


def test_hypothesis_evaluator_below_threshold() -> None:
    rec = EvidenceRecord(
        evidence_id="ev_below",
        source_id="STRING",
        subject_id="FOXO3",
        relation="activates",
        score=0.4,
        confidence=0.5,
    )
    score, passed = evaluate_hypothesis_support([rec], min_support_threshold=0.5)
    assert score == pytest.approx(0.2)
    assert passed is False


def test_hypothesis_evaluator_exact_and_above_threshold_with_unmeasured() -> None:
    records = [
        EvidenceRecord(
            evidence_id="ev_active",
            source_id="STRING",
            subject_id="FOXO3",
            relation="activates",
            score=1.0,
            confidence=0.5,
        ),
        EvidenceRecord(
            evidence_id="ev_skipped",
            source_id="GTEx",
            subject_id="FOXO3",
            relation="expressed_in",
            signal_state="NOT_MEASURED",
            confidence=0.9,
        ),
    ]
    exact_score, exact_passed = evaluate_hypothesis_support(records, min_support_threshold=0.5)
    assert exact_score == pytest.approx(0.5)
    assert exact_passed is True

    above_score, above_passed = evaluate_hypothesis_support(records, min_support_threshold=0.2)
    assert above_score == pytest.approx(0.5)
    assert above_passed is True


def test_hypothesis_evaluator_generator_and_none_score_fallback() -> None:
    stream = (
        EvidenceRecord(
            evidence_id=f"ev_gen_{idx}",
            source_id="STRING",
            subject_id="FOXO3",
            relation="binds",
            score=None,
            confidence=0.3,
        )
        for idx in range(2)
    )
    score, passed = evaluate_hypothesis_support(stream, min_support_threshold=0.6)
    assert score == pytest.approx(0.6)
    assert passed is True