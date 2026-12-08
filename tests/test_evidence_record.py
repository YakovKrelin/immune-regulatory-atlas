from dataclasses import FrozenInstanceError
import math
import pytest

from hypothesis_engine_v0_1.evidence_record import EvidenceRecord


def test_evidence_record_defaults_and_normalization() -> None:
    rec = EvidenceRecord(
        evidence_id="  ev_001  ",
        source_id="  STRING ",
        subject_id=" FOXO3 ",
        relation=" activates ",
        object_id=" AKT1 ",
        context_tags=(" aging ", "aging", " immune "),
        provenance={" release ": " v12.0 "},
        notes="  Curated interaction  ",
    )

    assert rec.evidence_id == "ev_001"
    assert rec.source_id == "STRING"
    assert rec.subject_id == "FOXO3"
    assert rec.relation == "activates"
    assert rec.object_id == "AKT1"
    assert rec.direction == "unknown"
    assert rec.signal_state == "MEASURED"
    assert rec.score is None
    assert rec.confidence == 1.0
    assert rec.context_tags == ("aging", "immune")
    assert rec.provenance == {"release": "v12.0"}
    assert rec.notes == "Curated interaction"


def test_evidence_record_valid_states_and_scores() -> None:
    rec_pos = EvidenceRecord(
        evidence_id="ev_002",
        source_id="GTEx",
        subject_id="IL6",
        relation="upregulated_in",
        direction="positive",
        signal_state="MEASURED",
        score=2.5,
        confidence=0.0,
    )
    assert rec_pos.score == 2.5
    assert rec_pos.confidence == 0.0

    rec_not_measured = EvidenceRecord(
        evidence_id="ev_003",
        source_id="TCGA",
        subject_id="TP53",
        relation="mutated_in",
        direction="negative",
        signal_state="NOT_MEASURED",
        score=None,
        confidence=1.0,
    )
    assert rec_not_measured.signal_state == "NOT_MEASURED"
    assert rec_not_measured.score is None

    rec_conflicting = EvidenceRecord(
        evidence_id="ev_004",
        source_id="COSMIC",
        subject_id="KRAS",
        relation="regulates",
        direction="neutral",
        signal_state="CONFLICTING",
        score=-0.25,
        confidence=0.5,
    )
    assert rec_conflicting.signal_state == "CONFLICTING"
    assert rec_conflicting.score == -0.25


def test_evidence_record_is_frozen() -> None:
    rec = EvidenceRecord(
        evidence_id="ev_005",
        source_id="STRING",
        subject_id="FOXO3",
        relation="activates",
    )
    with pytest.raises(FrozenInstanceError):
        rec.confidence = 0.2  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"evidence_id": ""},
        {"evidence_id": "   "},
        {"evidence_id": 123},
        {"source_id": ""},
        {"source_id": "   "},
        {"source_id": None},
        {"subject_id": ""},
        {"subject_id": "   "},
        {"subject_id": 99},
        {"relation": ""},
        {"relation": "   "},
        {"relation": None},
        {"object_id": ""},
        {"object_id": "   "},
        {"object_id": 42},
        {"direction": "invalid_direction"},
        {"signal_state": "INVALID_STATE"},
        {"confidence": -0.01},
        {"confidence": 1.01},
        {"confidence": True},
        {"confidence": "0.5"},
        {"confidence": math.nan},
        {"confidence": math.inf},
        {"score": True},
        {"score": "1.0"},
        {"score": math.nan},
        {"score": -math.inf},
        {"signal_state": "NOT_MEASURED", "score": 0.5},
        {"context_tags": ("",)},
        {"context_tags": ("   ",)},
        {"context_tags": (123,)},
        {"provenance": {"": "v1"}},
        {"provenance": {"   ": "v1"}},
        {"provenance": {123: "v1"}},
        {"provenance": {"release": ""}},
        {"provenance": {"release": "   "}},
        {"provenance": {"release": 123}},
        {"notes": ""},
        {"notes": "   "},
        {"notes": 77},
    ],
)
def test_evidence_record_validation_errors(kwargs: dict[str, object]) -> None:
    base: dict[str, object] = {
        "evidence_id": "ev_base",
        "source_id": "STRING",
        "subject_id": "FOXO3",
        "relation": "activates",
    }
    base.update(kwargs)
    with pytest.raises(ValueError):
        EvidenceRecord(**base)  # type: ignore[arg-type]