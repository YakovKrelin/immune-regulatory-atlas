from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.negative_evidence_schema import (
    NegativeEvidenceSpec,
    NegativeEvidenceType,
    NegativeEvidenceValidationResult,
    ObservedDirection,
    normalize_negative_evidence_type,
    normalize_observed_direction,
    validate_negative_evidence,
)
from hypothesis_engine_v0_1.perturbation_schema import (
    PerturbationSpec,
    PerturbationType,
    ReplicationSpec,
    TimeCourseSpec,
)


@pytest.mark.parametrize(
    ("raw_val", "expected"),
    [
        (NegativeEvidenceType.ABSENCE, NegativeEvidenceType.ABSENCE),
        ("absence", NegativeEvidenceType.ABSENCE),
        ("no_effect", NegativeEvidenceType.ABSENCE),
        ("opposite_direction", NegativeEvidenceType.OPPOSITE_DIRECTION),
        ("opposite direction", NegativeEvidenceType.OPPOSITE_DIRECTION),
        ("contradiction", NegativeEvidenceType.CONTRADICTION),
        ("conflict", NegativeEvidenceType.CONTRADICTION),
        ("irreproducibility", NegativeEvidenceType.IRREPRODUCIBILITY),
        ("failure_to_replicate", NegativeEvidenceType.IRREPRODUCIBILITY),
    ],
)
def test_normalize_negative_evidence_type_valid(raw_val, expected):
    assert normalize_negative_evidence_type(raw_val) is expected


@pytest.mark.parametrize("bad_val", [None, True, False, 42, "", "   ", "unknown_type"])
def test_normalize_negative_evidence_type_invalid(bad_val):
    assert normalize_negative_evidence_type(bad_val) is None


@pytest.mark.parametrize(
    ("raw_dir", "expected"),
    [
        (ObservedDirection.POSITIVE, ObservedDirection.POSITIVE),
        ("up", ObservedDirection.POSITIVE),
        ("down", ObservedDirection.NEGATIVE),
        ("no_change", ObservedDirection.NONE),
        ("discordant", ObservedDirection.MIXED),
    ],
)
def test_normalize_observed_direction_valid(raw_dir, expected):
    assert normalize_observed_direction(raw_dir) is expected


@pytest.mark.parametrize("bad_dir", [None, True, 0, "", "sideways"])
def test_normalize_observed_direction_invalid(bad_dir):
    assert normalize_observed_direction(bad_dir) is None


def test_validate_absence_valid_with_perturbation():
    pert = PerturbationSpec(
        perturbation_type=PerturbationType.INHIBITOR,
        target="TBK1",
        time_course=TimeCourseSpec(timepoints=(0.0, 2.0), unit="h"),
        replication=ReplicationSpec(biological_replicates=3),
    )
    spec = NegativeEvidenceSpec(
        evidence_type="no_effect",
        target="TBK1",
        expected_direction="positive",
        severity=0.6,
        perturbation=pert,
        notes=("No phosphorylation change observed",),
    )
    res = validate_negative_evidence(spec)
    assert isinstance(res, NegativeEvidenceValidationResult)
    assert res.is_valid is True
    assert res.spec is not None
    assert res.spec.evidence_type is NegativeEvidenceType.ABSENCE
    assert res.spec.observed_direction is ObservedDirection.NONE
    assert res.spec.expected_direction is ObservedDirection.POSITIVE
    assert res.errors == ()


def test_validate_absence_rejects_polar_observed_direction():
    spec = NegativeEvidenceSpec(
        evidence_type="absence",
        target="IRF3",
        observed_direction="positive",
    )
    res = validate_negative_evidence(spec)
    assert res.is_valid is False
    assert res.spec is None


def test_validate_opposite_direction_valid_and_invalid():
    valid_spec = NegativeEvidenceSpec(
        evidence_type="opposite_direction",
        target="SMAD3",
        expected_direction="positive",
        observed_direction="negative",
        severity=0.8,
    )
    valid_res = validate_negative_evidence(valid_spec)
    assert valid_res.is_valid is True
    assert valid_res.spec is not None
    assert valid_res.spec.observed_direction is ObservedDirection.NEGATIVE

    same_dir = NegativeEvidenceSpec(
        evidence_type="opposite_direction",
        target="SMAD3",
        expected_direction="positive",
        observed_direction="positive",
    )
    assert validate_negative_evidence(same_dir).is_valid is False

    missing_polar = NegativeEvidenceSpec(
        evidence_type="opposite_direction",
        target="SMAD3",
        expected_direction="none",
        observed_direction="negative",
    )
    assert validate_negative_evidence(missing_polar).is_valid is False


def test_validate_contradiction_and_irreproducibility():
    contra = NegativeEvidenceSpec(
        evidence_type="contradiction",
        target="IL1B",
        severity=0.75,
        notes=("Assay A upregulated while Assay B downregulated",),
    )
    contra_res = validate_negative_evidence(contra)
    assert contra_res.is_valid is True
    assert contra_res.spec is not None
    assert contra_res.spec.observed_direction is ObservedDirection.MIXED

    contra_mixed = NegativeEvidenceSpec(
        evidence_type="contradiction",
        target="IL1B",
        observed_direction="mixed",
        severity=0.70,
        notes=("Mixed direction across replicates",),
    )
    contra_mixed_res = validate_negative_evidence(contra_mixed)
    assert contra_mixed_res.is_valid is True
    assert contra_mixed_res.spec is not None
    assert contra_mixed_res.spec.observed_direction is ObservedDirection.MIXED

    contra_explicit_dir = NegativeEvidenceSpec(
        evidence_type="contradiction",
        target="IL1B",
        observed_direction="positive",
        severity=0.65,
        notes=("Conflicting baseline across cohorts",),
    )
    contra_explicit_res = validate_negative_evidence(contra_explicit_dir)
    assert contra_explicit_res.is_valid is True
    assert contra_explicit_res.spec is not None
    assert contra_explicit_res.spec.observed_direction is ObservedDirection.POSITIVE

    contra_explicit_neg = NegativeEvidenceSpec(
        evidence_type="contradiction",
        target="IL1B",
        observed_direction="negative",
        severity=0.60,
        notes=("Negative readout conflicts with prior positive report",),
    )
    contra_neg_res = validate_negative_evidence(contra_explicit_neg)
    assert contra_neg_res.is_valid is True
    assert contra_neg_res.spec is not None
    assert contra_neg_res.spec.observed_direction is ObservedDirection.NEGATIVE

    contra_none_with_notes = NegativeEvidenceSpec(
        evidence_type="contradiction",
        target="IL1B",
        observed_direction="none",
        notes=("Expected induction absent despite conflicting prior report",),
    )
    contra_none_valid = validate_negative_evidence(contra_none_with_notes)
    assert contra_none_valid.is_valid is True
    assert contra_none_valid.spec is not None
    assert contra_none_valid.spec.observed_direction is ObservedDirection.NONE

    contra_none_no_notes = NegativeEvidenceSpec(
        evidence_type="contradiction",
        target="IL1B",
        observed_direction="none",
        notes=(),
    )
    assert validate_negative_evidence(contra_none_no_notes).is_valid is False

    irrep = NegativeEvidenceSpec(
        evidence_type="irreproducibility",
        target="NFKBIA",
        replicate_agreement=0.90,
        severity=0.7,
        notes=("Failed to replicate in third independent run",),
    )
    irrep_res = validate_negative_evidence(irrep)
    assert irrep_res.is_valid is True
    assert irrep_res.spec is not None
    assert irrep_res.spec.observed_direction is ObservedDirection.MIXED
    assert len(irrep_res.warnings) == 1

    irrep_explicit_dir = NegativeEvidenceSpec(
        evidence_type="irreproducibility",
        target="NFKBIA",
        observed_direction="negative",
        replicate_agreement=0.30,
        severity=0.5,
        notes=("Second batch did not reproduce down-regulation",),
    )
    irrep_explicit_res = validate_negative_evidence(irrep_explicit_dir)
    assert irrep_explicit_res.is_valid is True
    assert irrep_explicit_res.spec is not None
    assert irrep_explicit_res.spec.observed_direction is ObservedDirection.NEGATIVE


def test_validate_negative_evidence_rejects_bad_types_scores_and_perturbation():
    assert validate_negative_evidence("not_a_spec").is_valid is False

    bad_fields = NegativeEvidenceSpec(
        evidence_type="bad_type",
        target="   ",
        expected_direction="bad_dir",
        observed_direction="bad_dir",
        severity=True,  # type: ignore[arg-type]
        perturbation=PerturbationSpec(perturbation_type="knockout", target=""),
        replicate_agreement=1.5,
        notes=("",),
    )
    res = validate_negative_evidence(bad_fields)
    assert res.is_valid is False
    assert len(res.errors) >= 6

    bad_notes_container = NegativeEvidenceSpec(
        evidence_type="absence",
        target="STAT3",
        notes="not_a_sequence",  # type: ignore[arg-type]
    )
    assert validate_negative_evidence(bad_notes_container).is_valid is False

    bad_rep_type = NegativeEvidenceSpec(
        evidence_type="absence",
        target="STAT3",
        replicate_agreement=float("nan"),
    )
    assert validate_negative_evidence(bad_rep_type).is_valid is False