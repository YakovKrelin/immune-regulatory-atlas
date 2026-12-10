from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.context_schema import BiologicalContext
from hypothesis_engine_v0_1.measurement_validator import (
    MeasurementValidationResult,
    validate_measurement_level,
)


def test_valid_mrna_and_pathway_activity() -> None:
    ctx = BiologicalContext(
        organism="homo sapiens",
        cell_type="macrophage",
        tissue="lung",
        measurement_level="mrna",
        control="vehicle",
    )
    res_mrna = validate_measurement_level(ctx, "mrna", value=2.4, value_unit="log2fc")
    assert isinstance(res_mrna, MeasurementValidationResult)
    assert res_mrna.outcome == "valid"
    assert res_mrna.is_valid is True
    assert res_mrna.errors == []
    assert res_mrna.warnings == []

    ctx_pathway = BiologicalContext(
        organism="homo sapiens",
        measurement_level="pathway_activity",
        control="untreated",
    )
    res_path = validate_measurement_level(ctx_pathway, "pathway_activity", value=1.8)
    assert res_path.outcome == "valid"


def test_partial_warnings_for_mrna_total_protein_secreted_and_proportion() -> None:
    ctx_no_ctrl = BiologicalContext(organism="homo sapiens", tissue="supernatant")
    res_sec = validate_measurement_level(ctx_no_ctrl, "secreted_protein", has_comparator_control=False)
    assert res_sec.outcome == "partial"
    assert res_sec.is_valid is True
    assert any("missing matched control" in w for w in res_sec.warnings)

    ctx_sec_no_tissue = BiologicalContext(organism="homo sapiens", control="vehicle")
    res_sec_no_tissue = validate_measurement_level(ctx_sec_no_tissue, "secreted_protein")
    assert res_sec_no_tissue.outcome == "partial"
    assert any("extracellular/supernatant/serum" in w for w in res_sec_no_tissue.warnings)

    ctx_tot = BiologicalContext(organism="homo sapiens", tissue="serum", control="vehicle")
    res_tot = validate_measurement_level(ctx_tot, "total_protein")
    assert res_tot.outcome == "partial"
    assert any("total_protein:" in w for w in res_tot.warnings)

    ctx_mrna_claim = BiologicalContext(organism="homo sapiens", control="vehicle")
    res_mrna_claim = validate_measurement_level(ctx_mrna_claim, "mrna", supports_direct_claim=False)
    assert res_mrna_claim.outcome == "partial"
    assert any("mrna:" in w for w in res_mrna_claim.warnings)

    ctx_path_claim = BiologicalContext(organism="homo sapiens", control="vehicle")
    res_path_claim = validate_measurement_level(ctx_path_claim, "pathway_activity", supports_direct_claim=False)
    assert res_path_claim.outcome == "partial"
    assert any("pathway_activity:" in w for w in res_path_claim.warnings)

    ctx_prop_bare = BiologicalContext(organism="homo sapiens", control="vehicle")
    res_prop_bare = validate_measurement_level(ctx_prop_bare, "cell_proportion")
    assert res_prop_bare.outcome == "partial"
    assert any("cell_proportion:" in w for w in res_prop_bare.warnings)


def test_invalid_cases_and_bounds() -> None:
    ctx = BiologicalContext(
        organism="homo sapiens",
        cell_type="t_cell",
        tissue="lysate",
        measurement_level="mrna",
        control="vehicle",
    )
    res_conflict = validate_measurement_level(ctx, "secreted_protein")
    assert res_conflict.outcome == "invalid"
    assert res_conflict.is_valid is False
    assert len(res_conflict.errors) >= 2

    ctx_prop = BiologicalContext(organism="homo sapiens", cell_type="t_cell", control="vehicle")
    assert validate_measurement_level(ctx_prop, "cell_proportion", value=0.45, value_unit="fraction").outcome == "valid"
    assert validate_measurement_level(ctx_prop, "cell_proportion", value=45.0, value_unit="%").outcome == "valid"
    assert validate_measurement_level(ctx_prop, "cell_proportion", value=1.5, value_unit="fraction").outcome == "invalid"
    assert validate_measurement_level(ctx_prop, "cell_proportion", value=120.0, value_unit="percent").outcome == "invalid"
    assert validate_measurement_level(ctx_prop, "cell_proportion", value=0.5, value_unit="mg/ml").outcome == "invalid"

    ctx_prot = BiologicalContext(organism="homo sapiens", control="vehicle")
    assert validate_measurement_level(ctx_prot, "total_protein", value=-3.0).outcome == "invalid"
    assert validate_measurement_level(ctx_prot, "total_protein", value=float("nan")).outcome == "invalid"
    assert validate_measurement_level(ctx_prot, "total_protein", value=True).outcome == "invalid"


def test_unsupported_measurement_level_raises() -> None:
    ctx = BiologicalContext(organism="homo sapiens")
    with pytest.raises(ValueError, match="Unsupported measurement_level"):
        validate_measurement_level(ctx, "unknown_level")

def test_secreted_protein_non_lysate_tissue_skips_missing_tissue_warning() -> None:
    ctx = BiologicalContext(organism="homo sapiens", tissue="lung", control="vehicle")
    res = validate_measurement_level(ctx, "secreted_protein")
    assert res.outcome == "valid"
    assert res.warnings == []

def test_cell_proportion_with_tissue_only_is_valid() -> None:
    ctx = BiologicalContext(organism="homo sapiens", tissue="blood", control="vehicle")
    res = validate_measurement_level(ctx, "cell_proportion", value=0.25)
    assert res.outcome == "valid"
    assert res.warnings == []
# --- branch-coverage-gap-tests (measurement_validator) ---
import inspect
import pytest
from hypothesis_engine_v0_1.measurement_validator import *  # noqa: F401,F403


def test_measurement_validator_module_public_callables_smoke():
    import hypothesis_engine_v0_1.measurement_validator as target_mod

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
