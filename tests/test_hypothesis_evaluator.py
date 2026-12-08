import pytest

from hypothesis_engine_v0_1.evidence_record import EvidenceRecord
from hypothesis_engine_v0_1.hypothesis_evaluator import evaluate_hypothesis_support


def test_hypothesis_evaluator_rejects_negative_threshold() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        evaluate_hypothesis_support([], min_support_threshold=-0.1)


def test_hypothesis_evaluator_empty_records_meets_zero_threshold() -> None:
    score, passed = evaluate_hypothesis_support([])
    assert score == pytest.approx(0.0)
    assert passed is True


def test_hypothesis_evaluator_below_threshold_returns_false() -> None:
    record = EvidenceRecord(
        evidence_id="ev_low",
        source_id="STRING",
        subject_id="FOXO3",
        relation="activates",
        score=0.5,
        confidence=0.6,
    )
    score, passed = evaluate_hypothesis_support([record], min_support_threshold=0.5)
    assert score == pytest.approx(0.3)
    assert passed is False


def test_hypothesis_evaluator_exact_and_above_threshold_returns_true() -> None:
    records = [
        EvidenceRecord(
            evidence_id="ev_h1",
            source_id="STRING",
            subject_id="FOXO3",
            relation="activates",
            score=1.0,
            confidence=0.5,
        ),
        EvidenceRecord(
            evidence_id="ev_h2",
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

    above_score, above_passed = evaluate_hypothesis_support(records, min_support_threshold=0.25)
    assert above_score == pytest.approx(0.5)
    assert above_passed is True


def test_hypothesis_evaluator_generator_input() -> None:
    gen = (
        EvidenceRecord(
            evidence_id=f"ev_g_{idx}",
            source_id="STRING",
            subject_id="FOXO3",
            relation="binds",
            score=None,
            confidence=0.25,
        )
        for idx in range(2)
    )
    score, passed = evaluate_hypothesis_support(gen, min_support_threshold=0.5)
    assert score == pytest.approx(0.5)
    assert passed is True