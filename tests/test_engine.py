from __future__ import annotations

from hypothesis_engine_v0_1.context_matching import match_context
from hypothesis_engine_v0_1.context_schema import BiologicalContext
from hypothesis_engine_v0_1.engine import run_hypothesis_engine
from hypothesis_engine_v0_1.inference_mode import resolve_inference_mode
from hypothesis_engine_v0_1.measurement_validator import validate_measurement_level


def test_core_modules_and_engine_entry_point_importable() -> None:
    assert callable(run_hypothesis_engine)
    assert callable(resolve_inference_mode)
    assert callable(match_context)
    assert callable(validate_measurement_level)

    ctx = BiologicalContext(
        organism="homo sapiens",
        cell_type="t_cell",
        tissue="blood",
        measurement_level="mrna",
        control="vehicle",
    )
    assert ctx.organism == "homo sapiens"
    assert ctx.measurement_level == "mrna"
