from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.measurement_level import (
    MeasurementLevel,
    MeasurementValidationResult,
    normalize_measurement_level,
    validate_measurement_level,
)


@pytest.mark.parametrize(
    ("raw_input", "expected"),
    [
        (MeasurementLevel.MRNA, MeasurementLevel.MRNA),
        ("mrna", MeasurementLevel.MRNA),
        ("mRNA", MeasurementLevel.MRNA),
        (" m-RNA ", MeasurementLevel.MRNA),
        ("transcriptomic", MeasurementLevel.MRNA),
        ("protein", MeasurementLevel.PROTEIN),
        ("PROT", MeasurementLevel.PROTEIN),
        ("secretion", MeasurementLevel.SECRETION),
        ("secreted", MeasurementLevel.SECRETION),
        ("activity", MeasurementLevel.ACTIVITY),
        ("functional activity", MeasurementLevel.ACTIVITY),
    ],
)
def test_normalize_measurement_level_valid(raw_input, expected):
    assert normalize_measurement_level(raw_input) is expected


@pytest.mark.parametrize(
    "invalid_input",
    [
        None,
        True,
        False,
        123,
        "",
        "   ",
        "unknown_assay",
        "dna_methylation",
    ],
)
def test_normalize_measurement_level_invalid(invalid_input):
    assert normalize_measurement_level(invalid_input) is None


def test_validate_measurement_level_valid_with_value_and_unit():
    res = validate_measurement_level("mRNA", value=2.5, unit="log2FC")
    assert isinstance(res, MeasurementValidationResult)
    assert res.is_valid is True
    assert res.level is MeasurementLevel.MRNA
    assert res.raw_level == "mRNA"
    assert res.errors == ()
    assert res.warnings == ()


def test_validate_measurement_level_non_standard_unit_warning():
    res = validate_measurement_level("protein", value=12.0, unit="tpm")
    assert res.is_valid is True
    assert res.level is MeasurementLevel.PROTEIN
    assert res.errors == ()
    assert len(res.warnings) == 1
    assert "non-standard" in res.warnings[0]


def test_validate_measurement_level_rejects_invalid_level():
    res = validate_measurement_level("invalid_level", value=1.0)
    assert res.is_valid is False
    assert res.level is None
    assert len(res.errors) == 1


def test_validate_measurement_level_invalid_level_with_unit_skips_unit_lookup():
    res = validate_measurement_level("invalid_level", unit="tpm")
    assert res.is_valid is False
    assert res.level is None
    assert res.warnings == ()
    assert len(res.errors) == 1


@pytest.mark.parametrize("bad_value", [True, "high", [1.0], float("nan"), float("inf"), float("-inf")])
def test_validate_measurement_level_rejects_bad_values(bad_value):
    res = validate_measurement_level("activity", value=bad_value)
    assert res.is_valid is False
    assert res.level is None
    assert len(res.errors) >= 1


def test_validate_measurement_level_allows_non_negative_when_disallowed():
    res = validate_measurement_level("secretion", value=0.0, allow_negative_value=False)
    assert res.is_valid is True
    assert res.level is MeasurementLevel.SECRETION
    assert res.errors == ()


def test_validate_measurement_level_rejects_negative_when_disallowed():
    res = validate_measurement_level("secretion", value=-0.5, allow_negative_value=False)
    assert res.is_valid is False
    assert res.level is None
    assert any("non-negative" in err for err in res.errors)


@pytest.mark.parametrize("bad_unit", ["", "   ", 42])
def test_validate_measurement_level_rejects_invalid_unit_type_or_blank(bad_unit):
    res = validate_measurement_level("protein", value=1.0, unit=bad_unit)
    assert res.is_valid is False
    assert res.level is None
    assert len(res.errors) >= 1