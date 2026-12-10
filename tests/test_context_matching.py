from __future__ import annotations

from hypothesis_engine_v0_1.context_matching import (
    ContextMatchPolicy,
    ContextMatchResult,
    match_context,
)
from hypothesis_engine_v0_1.context_schema import BiologicalContext


def test_exact_match_across_fields_and_units() -> None:
    target = BiologicalContext(
        organism="Homo sapiens",
        cell_type="Macrophage",
        cell_state="M1",
        tissue="Lung",
        stimulus="LPS",
        timepoint=1.0,
        timepoint_unit="d",
        dose=1.0,
        dose_unit="ug/ml",
        measurement_level="mrna",
        control="Vehicle",
    )
    observed = BiologicalContext(
        organism="homo sapiens",
        cell_type="macrophage",
        cell_state="m1",
        tissue="lung",
        stimulus="lps",
        timepoint=24.0,
        timepoint_unit="h",
        dose=1000.0,
        dose_unit="ng/ml",
        measurement_level="mrna",
        control="vehicle",
    )
    result = match_context(target, observed)
    assert isinstance(result, ContextMatchResult)
    assert result.status == "match"
    assert result.score == 1.0
    assert result.reasons == []
    assert result.field_states["timepoint"] == "exact"
    assert result.field_states["dose"] == "exact"


def test_partial_match_soft_fields_and_within_tolerance_windows() -> None:
    target = BiologicalContext(
        organism="homo sapiens",
        cell_type="macrophage",
        cell_state="resting",
        tissue="blood",
        stimulus="il-6",
        timepoint=24.0,
        timepoint_unit="h",
        dose=100.0,
        dose_unit="ng/ml",
    )
    observed = BiologicalContext(
        organism="homo sapiens",
        cell_type="macrophage",
        cell_state="activated",
        tissue="lung",
        stimulus="il-6",
        timepoint=25.0,
        timepoint_unit="h",
        dose=110.0,
        dose_unit="ng/ml",
    )
    result = match_context(target, observed)
    assert result.status == "partial"
    assert result.field_states["cell_state"] == "partial"
    assert result.field_states["tissue"] == "partial"
    assert result.field_states["timepoint"] == "partial"
    assert result.field_states["dose"] == "partial"
    assert 0.0 < result.score < 1.0
    assert len(result.reasons) == 4


def test_mismatch_on_hard_fields_and_large_deltas() -> None:
    target = BiologicalContext(
        organism="homo sapiens",
        stimulus="lps",
        timepoint=6.0,
        timepoint_unit="h",
        dose=10.0,
        dose_unit="nm",
        measurement_level="mrna",
        control="vehicle",
    )
    observed = BiologicalContext(
        organism="mus musculus",
        stimulus="il-6",
        timepoint=48.0,
        timepoint_unit="h",
        dose=500.0,
        dose_unit="nm",
        measurement_level="secreted_protein",
        control="untreated",
    )
    result = match_context(target, observed)
    assert result.status == "mismatch"
    assert result.field_states["organism"] == "mismatch"
    assert result.field_states["stimulus"] == "mismatch"
    assert result.field_states["measurement_level"] == "mismatch"
    assert result.field_states["control"] == "mismatch"
    assert result.field_states["timepoint"] == "mismatch"
    assert result.field_states["dose"] == "mismatch"
    assert len(result.reasons) == 6


def test_incompatible_dose_unit_families_and_zero_dose_edge() -> None:
    target_mass = BiologicalContext(organism="homo sapiens", dose=10.0, dose_unit="ng/ml")
    obs_molar = BiologicalContext(organism="homo sapiens", dose=10.0, dose_unit="nm")
    res_fam = match_context(target_mass, obs_molar)
    assert res_fam.status == "mismatch"
    assert res_fam.field_states["dose"] == "mismatch"

    target_zero = BiologicalContext(organism="homo sapiens", dose=0.0, dose_unit="nm")
    obs_nonzero = BiologicalContext(organism="homo sapiens", dose=5.0, dose_unit="nm")
    res_zero = match_context(target_zero, obs_nonzero)
    assert res_zero.status == "mismatch"
    assert res_zero.field_states["dose"] == "mismatch"


def test_unspecified_and_strict_missing_optional_policy() -> None:
    target = BiologicalContext(organism="homo sapiens", cell_type="t_cell")
    observed = BiologicalContext(organism="homo sapiens")

    default_res = match_context(target, observed)
    assert default_res.status == "match"
    assert default_res.field_states["cell_type"] == "unspecified"
    assert default_res.score == 1.0

    strict_policy = ContextMatchPolicy(strict_missing_optional=True)
    strict_res = match_context(target, observed, policy=strict_policy)
    assert strict_res.status == "mismatch"
    assert strict_res.field_states["cell_type"] == "mismatch"
    assert strict_res.score == 0.5

def test_empty_comparable_dimensions_returns_full_score() -> None:
    target = BiologicalContext(organism="homo sapiens")
    observed = BiologicalContext(organism="homo sapiens")
    res = match_context(target, observed)
    assert res.status == "match"
    assert res.score == 1.0
# --- branch-coverage-gap-tests (context_matching) ---
import inspect
import pytest
from hypothesis_engine_v0_1.context_matching import *  # noqa: F401,F403


def test_context_matching_module_public_callables_smoke():
    import hypothesis_engine_v0_1.context_matching as target_mod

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
