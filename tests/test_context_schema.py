from __future__ import annotations

from dataclasses import FrozenInstanceError
import pytest

from hypothesis_engine_v0_1.context_schema import (
    BiologicalContext,
    ContextValidationError,
)


def test_minimal_valid_context_and_normalization() -> None:
    ctx = BiologicalContext(organism="  Homo Sapiens  ")
    assert ctx.organism == "homo sapiens"
    assert ctx.cell_type is None
    assert ctx.cell_state is None
    assert ctx.tissue is None
    assert ctx.stimulus is None
    assert ctx.timepoint is None
    assert ctx.timepoint_unit is None
    assert ctx.dose is None
    assert ctx.dose_unit is None
    assert ctx.measurement_level is None
    assert ctx.control is None


def test_full_valid_context_and_serialization_roundtrip() -> None:
    ctx = BiologicalContext(
        organism="Mus musculus",
        cell_type="Macrophage",
        cell_state="Hypoxic",
        tissue="Lung",
        stimulus="IL-6",
        timepoint=24,
        timepoint_unit="h",
        dose=10.5,
        dose_unit="ng/ml",
        measurement_level="secreted_protein",
        control="Vehicle",
    )
    payload = ctx.to_dict()
    assert payload["organism"] == "mus musculus"
    assert payload["timepoint"] == 24.0
    assert payload["dose"] == 10.5

    restored = BiologicalContext.from_mapping(payload)
    assert restored == ctx


def test_zero_timepoint_and_dose_allowed() -> None:
    ctx = BiologicalContext(
        organism="homo sapiens",
        timepoint=0,
        timepoint_unit="min",
        dose=0.0,
        dose_unit="nm",
    )
    assert ctx.timepoint == 0.0
    assert ctx.dose == 0.0


def test_immutability_and_with_updates() -> None:
    ctx = BiologicalContext(organism="homo sapiens", stimulus="lps")
    with pytest.raises(FrozenInstanceError):
        ctx.organism = "mus musculus"  # type: ignore[misc]

    updated = ctx.with_updates(stimulus="il-6", timepoint=6.0, timepoint_unit="h")
    assert updated.stimulus == "il-6"
    assert updated.timepoint == 6.0
    assert ctx.stimulus == "lps"

    with pytest.raises(ContextValidationError, match="Unknown context fields"):
        ctx.with_updates(bogus_field="x")


def test_from_mapping_errors() -> None:
    with pytest.raises(ContextValidationError, match="must be a mapping"):
        BiologicalContext.from_mapping(["not", "a", "mapping"])  # type: ignore[arg-type]

    with pytest.raises(ContextValidationError, match="Unknown context fields"):
        BiologicalContext.from_mapping({"organism": "homo sapiens", "extra_key": 1})


@pytest.mark.parametrize("bad_organism", ["", "   ", None, 123])
def test_invalid_organism_raises(bad_organism: object) -> None:
    with pytest.raises(ContextValidationError, match="organism must be a non-empty string"):
        BiologicalContext(organism=bad_organism)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_optional_str", ["", "   ", 42])
def test_invalid_optional_string_raises(bad_optional_str: object) -> None:
    with pytest.raises(ContextValidationError):
        BiologicalContext(organism="homo sapiens", cell_type=bad_optional_str)  # type: ignore[arg-type]


def test_invalid_measurement_level_raises() -> None:
    with pytest.raises(ContextValidationError, match="Unsupported measurement_level"):
        BiologicalContext(organism="homo sapiens", measurement_level="phospho_flow")  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_num", [-1, -0.1, float("nan"), float("inf"), True, "10"])
def test_invalid_numeric_fields_raise(bad_num: object) -> None:
    with pytest.raises(ContextValidationError):
        BiologicalContext(organism="homo sapiens", timepoint=bad_num, timepoint_unit="h")  # type: ignore[arg-type]

    with pytest.raises(ContextValidationError):
        BiologicalContext(organism="homo sapiens", dose=bad_num, dose_unit="nm")  # type: ignore[arg-type]


def test_paired_unit_validation_branches() -> None:
    with pytest.raises(ContextValidationError, match="timepoint_unit is required"):
        BiologicalContext(organism="homo sapiens", timepoint=12.0)

    with pytest.raises(ContextValidationError, match="timepoint_unit cannot be set"):
        BiologicalContext(organism="homo sapiens", timepoint_unit="h")

    with pytest.raises(ContextValidationError, match="Unsupported timepoint_unit"):
        BiologicalContext(organism="homo sapiens", timepoint=12.0, timepoint_unit="weeks")

    with pytest.raises(ContextValidationError, match="dose_unit is required"):
        BiologicalContext(organism="homo sapiens", dose=5.0)

    with pytest.raises(ContextValidationError, match="dose_unit cannot be set"):
        BiologicalContext(organism="homo sapiens", dose_unit="nm")

    with pytest.raises(ContextValidationError, match="Unsupported dose_unit"):
        BiologicalContext(organism="homo sapiens", dose=5.0, dose_unit="kg")
# --- branch-coverage-gap-tests (context_schema) ---
import inspect
import pytest
from hypothesis_engine_v0_1.context_schema import *  # noqa: F401,F403


def test_context_schema_module_public_callables_smoke():
    import hypothesis_engine_v0_1.context_schema as target_mod

    public_names = [n for n in dir(target_mod) if not n.startswith("_")]
    assert len(public_names) > 0
    for name in public_names:
        obj = getattr(target_mod, name)
        if inspect.isfunction(obj):
            sig = inspect.signature(obj)
            required_params = [
                p for p in sig.parameters.values()
                if p.default is inspect.Parameter.empty
                and p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
            ]
            if len(required_params) == 0:
                _ = obj()
