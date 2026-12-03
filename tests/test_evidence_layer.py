from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.evidence_layer import (
    EvidenceLayer,
    EvidenceRecord,
    EvidenceStrength,
    EvidenceType,
)


def test_evidence_record_creation_and_retrieval() -> None:
    rec = EvidenceRecord(
        evidence_id="EV001",
        source_type="dataset",
        source_id="GSE_MACROPHAGE_HYPOXIA_01",
        context={"species": "Homo sapiens", "cell_type": "macrophage", "oxygen": "1%"},
        evidence_type=EvidenceType.TRANSCRIPTOMIC,
        evidence_strength=EvidenceStrength.STRONG,
        limitations=("Small sample size",),
        provenance={"pipeline": "rnaseq_norm_v1", "bundle_hash": "abc123"},
    )
    layer = EvidenceLayer()
    layer.add_record(rec)

    fetched = layer.get_by_id("EV001")
    assert fetched is not None
    assert fetched.source_id == "GSE_MACROPHAGE_HYPOXIA_01"
    assert fetched.evidence_strength == EvidenceStrength.STRONG
    assert fetched.provenance["pipeline"] == "rnaseq_norm_v1"


def test_duplicate_evidence_id_raises_value_error() -> None:
    rec1 = EvidenceRecord(evidence_id="EV001", source_type="pub", source_id="PMID:100")
    rec2 = EvidenceRecord(evidence_id="EV001", source_type="pub", source_id="PMID:101")
    layer = EvidenceLayer()
    layer.add_record(rec1)

    with pytest.raises(ValueError, match="Duplicate evidence_id"):
        layer.add_record(rec2)


def test_active_records_excludes_retracted_by_default() -> None:
    active = EvidenceRecord(
        evidence_id="EV002",
        source_type="assay",
        source_id="ASSAY_02",
        evidence_strength=EvidenceStrength.MODERATE,
    )
    retracted = EvidenceRecord(
        evidence_id="EV003",
        source_type="assay",
        source_id="ASSAY_03",
        evidence_strength=EvidenceStrength.RETRACTED,
    )
    layer = EvidenceLayer(records=[active, retracted])

    assert [r.evidence_id for r in layer.active_records()] == ["EV002"]
    assert len(layer.active_records(include_retracted=True)) == 2


def test_filter_by_context_and_summarize_strength() -> None:
    r1 = EvidenceRecord(
        evidence_id="EV010",
        source_type="dataset",
        source_id="DS10",
        context={"tissue": "lung", "hypoxia": True},
        evidence_strength=EvidenceStrength.STRONG,
    )
    r2 = EvidenceRecord(
        evidence_id="EV011",
        source_type="dataset",
        source_id="DS11",
        context={"tissue": "lung", "hypoxia": False},
        evidence_strength=EvidenceStrength.WEAK,
    )
    r3 = EvidenceRecord(
        evidence_id="EV012",
        source_type="dataset",
        source_id="DS12",
        context={"tissue": "lung", "hypoxia": True},
        evidence_strength=EvidenceStrength.RETRACTED,
    )
    layer = EvidenceLayer()
    layer.add_many([r1, r2, r3])

    lung_hypoxia = layer.filter_by_context({"tissue": "lung", "hypoxia": True})
    assert [r.evidence_id for r in lung_hypoxia] == ["EV010"]

    summary = layer.summarize_strength()
    assert summary["strong"] == 1
    assert summary["weak"] == 1
    assert summary["retracted"] == 1


@pytest.mark.parametrize(
    ("field_name", "bad_value", "match_msg"),
    [
        ("evidence_id", "", "evidence_id must be non-empty"),
        ("source_type", " ", "source_type must be non-empty"),
        ("source_id", "", "source_id must be non-empty"),
    ],
)
def test_evidence_record_requires_non_empty_identifiers(
    field_name: str, bad_value: str, match_msg: str
) -> None:
    kwargs = {
        "evidence_id": "EV_OK",
        "source_type": "dataset",
        "source_id": "SRC_OK",
    }
    kwargs[field_name] = bad_value
    with pytest.raises(ValueError, match=match_msg):
        EvidenceRecord(**kwargs)
