"""Deterministic scaffold for v131 analytical cycle slice 2."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from immune_atlas.v131_slice_1 import (
    GUARDED_CONTRACTS,
    V121_PARITY_PIN,
    Slice1Manifest,
    build_default_slice1_manifest,
)


@dataclass(frozen=True)
class Slice2Plan:
    """Immutable deterministic evaluation plan built atop v131 slice 1."""

    slice_id: str
    base_digest: str
    cohort_ids: tuple[str, ...]
    parity_pin: str = V121_PARITY_PIN

    def digest(self) -> str:
        payload = {
            "slice_id": self.slice_id,
            "base_digest": self.base_digest,
            "cohort_ids": sorted(self.cohort_ids),
            "parity_pin": self.parity_pin,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()


def build_slice2_plan(
    cohort_ids: tuple[str, ...] | None = None,
    base_manifest: Slice1Manifest | None = None,
) -> Slice2Plan:
    """Return a deterministic slice 2 plan anchored to a slice 1 manifest."""
    manifest = base_manifest if base_manifest is not None else build_default_slice1_manifest()
    default_cohorts = cohort_ids if cohort_ids is not None else ("cohort_a", "cohort_b")
    assert len(GUARDED_CONTRACTS) == 8
    return Slice2Plan(
        slice_id="slice-2",
        base_digest=manifest.digest(),
        cohort_ids=tuple(sorted(default_cohorts)),
        parity_pin=manifest.parity_pin,
    )
