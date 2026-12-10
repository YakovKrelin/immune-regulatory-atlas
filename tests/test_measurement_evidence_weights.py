from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.measurement_evidence_weights import (
    DEFAULT_MEASUREMENT_LEVEL_WEIGHTS,
    WeightedEvidenceResult,
    apply_measurement_weight_to_evidence,
    build_measurement_weight_map,
    get_measurement_level_weight,
)
from hypothesis_engine_v0_1.measurement_level import MeasurementLevel


def test_default_weight_ordering():
    assert DEFAULT_MEASUREMENT_LEVEL_WEIGHTS[MeasurementLevel.MRNA] == pytest.approx(0.50)
    assert DEFAULT_MEASUREMENT_LEVEL_WEIGHTS[MeasurementLevel.PROTEIN] == pytest.approx(0.75)
    assert DEFAULT_MEASUREMENT_LEVEL_WEIGHTS[MeasurementLevel.SECRETION] == pytest.approx(0.85)
    assert DEFAULT_MEASUREMENT_LEVEL_WEIGHTS[MeasurementLevel.ACTIVITY] == pytest.approx(1.00)
    assert (
        DEFAULT_MEASUREMENT_LEVEL_WEIGHTS[MeasurementLevel.MRNA]
        < DEFAULT_MEASUREMENT_LEVEL_WEIGHTS[MeasurementLevel.PROTEIN]
        < DEFAULT_MEASUREMENT_LEVEL_WEIGHTS[MeasurementLevel.SECRETION]
        < DEFAULT_MEASUREMENT_LEVEL_WEIGHTS[MeasurementLevel.ACTIVITY]
    )


@pytest.mark.parametrize(
    ("raw_level", "expected_weight"),
    [
        ("mrna", 0.50),
        ("protein", 0.75),
        ("secretion", 0.85),
        ("activity", 1.00),
        ("functional activity", 1.00),
    ],
)
def test_get_measurement_level_weight_defaults(raw_level, expected_weight):
    assert get_measurement_level_weight(raw_level) == pytest.approx(expected_weight)


def test_get_measurement_level_weight_invalid_level():
    with pytest.raises(ValueError, match="Unsupported or invalid measurement level"):
        get_measurement_level_weight("unknown_level")


def test_build_measurement_weight_map_with_custom_override():
    wmap = build_measurement_weight_map({"mRNA": 0.4, MeasurementLevel.ACTIVITY: 0.95})
    assert wmap[MeasurementLevel.MRNA] == pytest.approx(0.4)
    assert wmap[MeasurementLevel.ACTIVITY] == pytest.approx(0.95)
    assert wmap[MeasurementLevel.PROTEIN] == pytest.approx(0.75)


@pytest.mark.parametrize("bad_key", ["invalid_axis", None, 123])
def test_build_measurement_weight_map_rejects_invalid_key(bad_key):
    with pytest.raises(ValueError, match="Unsupported measurement level key"):
        build_measurement_weight_map({bad_key: 0.5})


@pytest.mark.parametrize("bad_weight", [True, "0.5"])
def test_build_measurement_weight_map_rejects_non_numeric_weight(bad_weight):
    with pytest.raises(ValueError, match="must be numeric"):
        build_measurement_weight_map({"protein": bad_weight})


@pytest.mark.parametrize("bad_weight", [0.0, -0.1, 1.5, float("nan"), float("inf")])
def test_build_measurement_weight_map_rejects_out_of_range_weight(bad_weight):
    with pytest.raises(ValueError, match="must be finite and in"):
        build_measurement_weight_map({"protein": bad_weight})


def test_apply_measurement_weight_to_evidence_valid_with_unit_warning():
    res = apply_measurement_weight_to_evidence(0.8, "secretion", unit="pg/ml")
    assert isinstance(res, WeightedEvidenceResult)
    assert res.is_valid is True
    assert res.level is MeasurementLevel.SECRETION
    assert res.raw_score == pytest.approx(0.8)
    assert res.measurement_weight == pytest.approx(0.85)
    assert res.weighted_score == pytest.approx(0.68)
    assert res.errors == ()
    assert res.warnings == ()

    warn_res = apply_measurement_weight_to_evidence(0.8, "protein", unit="tpm")
    assert warn_res.is_valid is True
    assert len(warn_res.warnings) == 1


def test_apply_measurement_weight_to_evidence_allows_negative_when_enabled():
    res = apply_measurement_weight_to_evidence(
        -0.4,
        "mrna",
        allow_negative_score=True,
    )
    assert res.is_valid is True
    assert res.weighted_score == pytest.approx(-0.2)


@pytest.mark.parametrize("bad_score", [True, "high", float("nan"), float("inf"), -0.2])
def test_apply_measurement_weight_to_evidence_rejects_invalid_score(bad_score):
    res = apply_measurement_weight_to_evidence(bad_score, "activity")
    assert res.is_valid is False
    assert res.weighted_score is None
    assert len(res.errors) >= 1


def test_apply_measurement_weight_to_evidence_rejects_invalid_level_and_bad_weights():
    bad_level = apply_measurement_weight_to_evidence(0.5, "not_a_level")
    assert bad_level.is_valid is False
    assert bad_level.level is None
    assert len(bad_level.errors) >= 1

    bad_weights = apply_measurement_weight_to_evidence(0.5, "mrna", weights={"mrna": 2.0})
    assert bad_weights.is_valid is False
    assert bad_weights.measurement_weight is None
    assert len(bad_weights.errors) >= 1