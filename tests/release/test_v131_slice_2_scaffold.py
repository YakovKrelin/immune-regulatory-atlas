"""Deterministic verification tests for v131 slice 2 scaffold."""

from immune_atlas.v131_slice_1 import V121_PARITY_PIN, build_default_slice1_manifest
from immune_atlas.v131_slice_2 import build_slice2_plan


def test_v131_slice_2_plan_is_deterministic() -> None:
    manifest = build_default_slice1_manifest()
    first = build_slice2_plan(("cohort_b", "cohort_a"), manifest)
    second = build_slice2_plan(("cohort_a", "cohort_b"), manifest)

    assert first == second
    assert first.digest() == second.digest()
    assert first.base_digest == manifest.digest()
    assert first.parity_pin == V121_PARITY_PIN
