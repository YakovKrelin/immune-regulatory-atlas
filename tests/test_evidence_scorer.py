import pytest

from hypothesis_engine_v0_1.evidence_record import EvidenceRecord
from hypothesis_engine_v0_1.evidence_scorer import compute_weighted_evidence


def test_evidence_scorer_empty_iterable() -> None:
    assert compute_weighted_evidence([]) == 0.0


def test_evidence_scorer_skips_not_measured() -> None:
    unmeasured = EvidenceRecord(
        evidence_id="ev_unmeasured",
        source_id="GTEx",
        subject_id="FOXO3",
        relation="expressed_in",
        signal_state="NOT_MEASURED",
        confidence=0.8,
        score=None,
    )
    assert compute_weighted_evidence([unmeasured]) == 0.0


def test_evidence_scorer_uses_confidence_when_score_is_none() -> None:
    rec_none_score = EvidenceRecord(
        evidence_id="ev_no_score",
        source_id="STRING",
        subject_id="FOXO3",
        relation="interacts_with",
        signal_state="MEASURED",
        score=None,
        confidence=0.6,
    )
    assert compute_weighted_evidence([rec_none_score]) == pytest.approx(0.6)


def test_evidence_scorer_multiplies_score_and_confidence() -> None:
    rec_scored = EvidenceRecord(
        evidence_id="ev_scored",
        source_id="TCGA",
        subject_id="FOXO3",
        relation="associated_with",
        signal_state="CONFLICTING",
        score=2.0,
        confidence=0.5,
    )
    assert compute_weighted_evidence([rec_scored]) == pytest.approx(1.0)


def test_evidence_scorer_mixed_records_and_generator() -> None:
    records = (
        rec
        for rec in [
            EvidenceRecord(
                evidence_id="ev_m1",
                source_id="STRING",
                subject_id="FOXO3",
                relation="activates",
                score=1.5,
                confidence=0.4,
            ),
            EvidenceRecord(
                evidence_id="ev_m2",
                source_id="STRING",
                subject_id="AKT1",
                relation="binds",
                score=None,
                confidence=0.25,
            ),
            EvidenceRecord(
                evidence_id="ev_m3",
                source_id="GTEx",
                subject_id="IL6",
                relation="expressed_in",
                signal_state="NOT_MEASURED",
                confidence=0.9,
            ),
        ]
    )
    # 1.5 * 0.4 + 0.25 + 0.0 = 0.85
    assert compute_weighted_evidence(records) == pytest.approx(0.85)