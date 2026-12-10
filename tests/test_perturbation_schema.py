from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.perturbation_schema import (
    PerturbationSpec,
    PerturbationType,
    PerturbationValidationResult,
    ReplicationSpec,
    TimeCourseSpec,
    normalize_perturbation_type,
    validate_perturbation,
)


@pytest.mark.parametrize(
    ("raw_val", "expected"),
    [
        (PerturbationType.KNOCKDOWN, PerturbationType.KNOCKDOWN),
        ("knockdown", PerturbationType.KNOCKDOWN),
        ("siRNA", PerturbationType.KNOCKDOWN),
        ("sh-RNA", PerturbationType.KNOCKDOWN),
        ("knockout", PerturbationType.KNOCKOUT),
        ("KO", PerturbationType.KNOCKOUT),
        ("crispr", PerturbationType.CRISPR),
        ("CRISPRi", PerturbationType.CRISPR),
        ("blocking antibody", PerturbationType.BLOCKING_ANTIBODY),
        ("blocking_antibody", PerturbationType.BLOCKING_ANTIBODY),
        ("inhibitor", PerturbationType.INHIBITOR),
        ("small_molecule_inhibitor", PerturbationType.INHIBITOR),
        ("activation", PerturbationType.ACTIVATION),
        ("overexpression", PerturbationType.ACTIVATION),
    ],
)
def test_normalize_perturbation_type_valid(raw_val, expected):
    assert normalize_perturbation_type(raw_val) is expected


@pytest.mark.parametrize("bad_val", [None, True, False, 10, "", "   ", "unknown_modality"])
def test_normalize_perturbation_type_invalid(bad_val):
    assert normalize_perturbation_type(bad_val) is None


def test_validate_perturbation_valid_full_spec():
    tc = TimeCourseSpec(timepoints=(0.0, 2.0, 6.0, 24.0), unit="h")
    assert tc.is_time_course is True

    rep = ReplicationSpec(biological_replicates=3, technical_replicates=2, independent_runs=2)
    spec = PerturbationSpec(
        perturbation_type="inhibitor",
        target="IRAK4",
        agent="PF-06650833",
        time_course=tc,
        replication=rep,
        has_perturbation=True,
    )
    res = validate_perturbation(spec)
    assert isinstance(res, PerturbationValidationResult)
    assert res.is_valid is True
    assert res.errors == ()
    assert res.warnings == ()
    assert res.spec is not None
    assert res.spec.perturbation_type is PerturbationType.INHIBITOR
    assert res.spec.target == "IRAK4"
    assert res.spec.agent == "PF-06650833"


def test_validate_perturbation_single_timepoint_and_low_replicate_warnings():
    spec = PerturbationSpec(
        perturbation_type=PerturbationType.BLOCKING_ANTIBODY,
        target="IL6R",
        time_course=TimeCourseSpec(timepoints=(4.0,), unit="h"),
        replication=ReplicationSpec(biological_replicates=1, technical_replicates=0, independent_runs=1),
    )
    res = validate_perturbation(spec)
    assert res.is_valid is True
    assert len(res.warnings) == 2


def test_validate_perturbation_observation_only_mode():
    obs = PerturbationSpec(
        perturbation_type=None,
        target="STAT3",
        time_course=TimeCourseSpec(),
        replication=ReplicationSpec(biological_replicates=4, technical_replicates=1, independent_runs=1),
        has_perturbation=False,
    )
    res = validate_perturbation(obs)
    assert res.is_valid is True
    assert res.spec is not None
    assert res.spec.has_perturbation is False
    assert res.spec.perturbation_type is None
    assert res.spec.target is None
    assert len(res.warnings) == 1


def test_validate_perturbation_observation_only_rejects_perturbation_type():
    bad_obs = PerturbationSpec(
        perturbation_type="knockout",
        has_perturbation=False,
    )
    res = validate_perturbation(bad_obs)
    assert res.is_valid is False
    assert res.spec is None
    assert any("perturbation_type must be None" in err for err in res.errors)


@pytest.mark.parametrize("bad_spec", ["not_a_spec", None, 42])
def test_validate_perturbation_rejects_non_spec_object(bad_spec):
    res = validate_perturbation(bad_spec)
    assert res.is_valid is False
    assert res.spec is None


def test_validate_perturbation_rejects_non_bool_has_perturbation():
    spec = PerturbationSpec(perturbation_type="crispr", target="JAK1", has_perturbation="yes")  # type: ignore[arg-type]
    res = validate_perturbation(spec)
    assert res.is_valid is False
    assert any("has_perturbation must be a boolean" in err for err in res.errors)


def test_validate_perturbation_rejects_missing_target_type_and_bad_agent():
    spec = PerturbationSpec(
        perturbation_type="bad_type",
        target="   ",
        agent="   ",
    )
    res = validate_perturbation(spec)
    assert res.is_valid is False
    assert len(res.errors) >= 3


def test_validate_perturbation_time_course_errors():
    bad_tc_obj = PerturbationSpec(
        perturbation_type="knockdown",
        target="MYD88",
        time_course="invalid_tc",  # type: ignore[arg-type]
    )
    assert validate_perturbation(bad_tc_obj).is_valid is False

    bad_points_seq = PerturbationSpec(
        perturbation_type="knockdown",
        target="MYD88",
        time_course=TimeCourseSpec(timepoints="0,1", unit="h"),  # type: ignore[arg-type]
    )
    assert validate_perturbation(bad_points_seq).is_valid is False

    bad_pt_types = PerturbationSpec(
        perturbation_type="knockdown",
        target="MYD88",
        time_course=TimeCourseSpec(timepoints=(True, -1.0, float("nan")), unit="h"),  # type: ignore[arg-type]
    )
    assert validate_perturbation(bad_pt_types).is_valid is False

    non_increasing = PerturbationSpec(
        perturbation_type="knockdown",
        target="MYD88",
        time_course=TimeCourseSpec(timepoints=(2.0, 2.0), unit="h"),
    )
    assert validate_perturbation(non_increasing).is_valid is False

    bad_unit = PerturbationSpec(
        perturbation_type="knockdown",
        target="MYD88",
        time_course=TimeCourseSpec(timepoints=(1.0, 2.0), unit=""),
    )
    assert validate_perturbation(bad_unit).is_valid is False

    missing_unit_for_points = PerturbationSpec(
        perturbation_type="knockdown",
        target="MYD88",
        time_course=TimeCourseSpec(timepoints=(1.0, 2.0), unit=None),
    )
    assert validate_perturbation(missing_unit_for_points).is_valid is False


def test_validate_perturbation_replication_errors():
    bad_rep_obj = PerturbationSpec(
        perturbation_type="activation",
        target="NFKB1",
        replication="invalid_rep",  # type: ignore[arg-type]
    )
    assert validate_perturbation(bad_rep_obj).is_valid is False

    bad_counts = PerturbationSpec(
        perturbation_type="activation",
        target="NFKB1",
        replication=ReplicationSpec(
            biological_replicates=True,  # type: ignore[arg-type]
            technical_replicates=-1,
            independent_runs=0,
        ),
    )
    assert validate_perturbation(bad_counts).is_valid is False