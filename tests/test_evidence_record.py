from dataclasses import FrozenInstanceError
import pytest

from hypothesis_engine_v0_1.evidence_record import EvidenceRecord


def test_evidence_record_defaults_and_immutability() -> None:
    rec = EvidenceRecord(
        evidence_id="ev_001",
        source_id="STRING",
        subject_id="FOXO3",
        relation="activates",
    )
    assert rec.evidence_id == "ev_001"
    assert rec.source_id == "STRING"
    assert rec.subject_id == "FOXO3"
    assert rec.relation == "activates"
    assert rec.score is None
    assert rec.confidence == pytest.approx(0.0)
    assert rec.signal_state == "MEASURED"

    with pytest.raises(FrozenInstanceError):
        rec.confidence = 0.9  # type: ignore[misc]


def test_evidence_record_custom_score_and_signal_state() -> None:
    rec = EvidenceRecord(
        evidence_id="ev_002",
        source_id="TCGA",
        subject_id="FOXO3",
        relation="associated_with",
        score=2.0,
        confidence=0.85,
        signal_state="CONFLICTING",
    )
    assert rec.score == pytest.approx(2.0)
    assert rec.confidence == pytest.approx(0.85)
    assert rec.signal_state == "CONFLICTING"


@pytest.mark.parametrize(
    ("kwargs", "expected_field"),
    [
        ({"evidence_id": ""}, "evidence_id"),
        ({"evidence_id": "   "}, "evidence_id"),
        ({"source_id": ""}, "source_id"),
        ({"subject_id": "\t"}, "subject_id"),
        ({"relation": " "}, "relation"),
        ({"signal_state": ""}, "signal_state"),
        ({"signal_state": "   "}, "signal_state"),
    ],
)
def test_evidence_record_rejects_blank_string_fields(
    kwargs: dict[str, str],
    expected_field: str,
) -> None:
    base = {
        "evidence_id": "ev_003",
        "source_id": "STRING",
        "subject_id": "FOXO3",
        "relation": "activates",
    }
    base.update(kwargs)
    with pytest.raises(ValueError, match=expected_field):
        EvidenceRecord(**base)


@pytest.mark.parametrize("bad_conf", [-0.01, 1.01, float("nan")])
def test_evidence_record_rejects_invalid_confidence(bad_conf: float) -> None:
    with pytest.raises(ValueError, match="confidence"):
        EvidenceRecord(
            evidence_id="ev_004",
            source_id="STRING",
            subject_id="FOXO3",
            relation="activates",
            confidence=bad_conf,
        )


@pytest.mark.parametrize("bad_score", [float("nan"), float("inf"), float("-inf")])
def test_evidence_record_rejects_non_finite_score(bad_score: float) -> None:
    with pytest.raises(ValueError, match="score"):
        EvidenceRecord(
            evidence_id="ev_005",
            source_id="STRING",
            subject_id="FOXO3",
            relation="activates",
            score=bad_score,
        )