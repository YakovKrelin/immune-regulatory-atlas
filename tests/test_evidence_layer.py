from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.evidence_layer import (
    EvidenceLayer,
    EvidenceRecord,
    EvidenceStrength,
    EvidenceType,
)


def test_evidence_record_rejects_blank_required_fields() -> None:
    for bad_id in ("", "   "):
        with pytest.raises(ValueError, match="evidence_id"):
            EvidenceRecord(evidence_id=bad_id, source_type="bulk_rnaseq", source_id="GSE1000")

    for bad_source_type in ("", "  "):
        with pytest.raises(ValueError, match="source_type"):
            EvidenceRecord(evidence_id="ev_1", source_type=bad_source_type, source_id="GSE1000")

    for bad_source_id in ("", "\t"):
        with pytest.raises(ValueError, match="source_id"):
            EvidenceRecord(evidence_id="ev_2", source_type="bulk_rnaseq", source_id=bad_source_id)


def test_add_get_duplicate_and_retracted_filtering() -> None:
    layer = EvidenceLayer()
    assert layer.get_by_id("missing") is None

    rec_active = EvidenceRecord(
        evidence_id="ev_1",
        source_type="proteomics",
        source_id="PXD001",
        context={"tissue": "lung", "condition": "hypoxia"},
        evidence_type=EvidenceType.PROTEOMIC,
        evidence_strength=EvidenceStrength.STRONG,
    )
    rec_retracted = EvidenceRecord(
        evidence_id="ev_2",
        source_type="literature",
        source_id="PMID99999",
        context={"tissue": "lung", "condition": "hypoxia"},
        evidence_type=EvidenceType.LITERATURE_REPORT,
        evidence_strength=EvidenceStrength.RETRACTED,
    )
    rec_weak = EvidenceRecord(
        evidence_id="ev_3",
        source_type="perturbation",
        source_id="CRISPR_01",
        context={"tissue": "spleen"},
        evidence_type=EvidenceType.PERTURBATION,
        evidence_strength=EvidenceStrength.WEAK,
    )

    layer.add_many([rec_active, rec_retracted, rec_weak])
    assert layer.get_by_id("ev_2") == rec_retracted

    with pytest.raises(ValueError, match="Duplicate evidence_id"):
        layer.add_record(rec_active)

    assert [r.evidence_id for r in layer.active_records()] == ["ev_1", "ev_3"]
    assert [r.evidence_id for r in layer.active_records(include_retracted=True)] == ["ev_1", "ev_2", "ev_3"]


def test_filter_by_context_and_summarize_strength() -> None:
    layer = EvidenceLayer()
    layer.add_many(
        [
            EvidenceRecord(
                evidence_id="ev_a",
                source_type="rnaseq",
                source_id="S1",
                context={"organ": "lung", "state": "inflamed"},
                evidence_strength=EvidenceStrength.MODERATE,
            ),
            EvidenceRecord(
                evidence_id="ev_b",
                source_type="rnaseq",
                source_id="S2",
                context={"organ": "lung", "state": "baseline"},
                evidence_strength=EvidenceStrength.RETRACTED,
            ),
            EvidenceRecord(
                evidence_id="ev_c",
                source_type="clinical",
                source_id="C1",
                context={"organ": "lung", "state": "inflamed"},
                evidence_type=EvidenceType.CLINICAL_OBSERVATION,
                evidence_strength=EvidenceStrength.CONFLICTING,
            ),
        ]
    )

    assert [r.evidence_id for r in layer.filter_by_context({"organ": "lung"})] == ["ev_a", "ev_c"]
    assert [r.evidence_id for r in layer.filter_by_context({"organ": "lung"}, include_retracted=True)] == [
        "ev_a",
        "ev_b",
        "ev_c",
    ]
    assert [r.evidence_id for r in layer.filter_by_context({"organ": "lung", "state": "inflamed"})] == [
        "ev_a",
        "ev_c",
    ]

    assert layer.summarize_strength() == {
        EvidenceStrength.STRONG.value: 0,
        EvidenceStrength.MODERATE.value: 1,
        EvidenceStrength.WEAK.value: 0,
        EvidenceStrength.CONFLICTING.value: 1,
        EvidenceStrength.RETRACTED.value: 1,
    }


def test_filter_by_context_skips_non_matching_records() -> None:
    layer = EvidenceLayer()
    layer.add_many(
        [
            EvidenceRecord(
                evidence_id="ev_match",
                source_type="rnaseq",
                source_id="S1",
                context={"tissue": "lung", "oxygen": "hypoxia"},
                evidence_strength=EvidenceStrength.STRONG,
            ),
            EvidenceRecord(
                evidence_id="ev_mismatch",
                source_type="rnaseq",
                source_id="S2",
                context={"tissue": "lung", "oxygen": "normoxia"},
                evidence_strength=EvidenceStrength.STRONG,
            ),
        ]
    )

    filtered = layer.filter_by_context({"tissue": "lung", "oxygen": "hypoxia"})
    assert [r.evidence_id for r in filtered] == ["ev_match"]
