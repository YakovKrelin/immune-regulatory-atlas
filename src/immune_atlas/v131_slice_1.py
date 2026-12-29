"""Deterministic scaffold for v131 analytical cycle slice 1."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

V121_PARITY_PIN = "b378d5d51eae745ef5c7a4cd8691cd7066ddbb26"
GUARDED_CONTRACTS = (
    "v121_contract",
    "v122_contract",
    "v123_contract",
    "v124_contract",
    "v125_contract",
    "v126_contract",
    "v127_contract",
    "v128_contract",
)


@dataclass(frozen=True)
class Slice1Manifest:
    """Immutable descriptor for a deterministic v131 slice 1 run."""

    cycle: str
    slice_id: str
    axis_ids: tuple[str, ...]
    parity_pin: str = V121_PARITY_PIN

    def digest(self) -> str:
        payload = {
            "cycle": self.cycle,
            "slice_id": self.slice_id,
            "axis_ids": sorted(self.axis_ids),
            "parity_pin": self.parity_pin,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()


def build_default_slice1_manifest(axis_ids: tuple[str, ...] | None = None) -> Slice1Manifest:
    """Return a deterministic slice 1 manifest with sorted axis coverage."""
    default_axes = axis_ids if axis_ids is not None else ("ifng", "hypoxia", "tnf_il1")
    return Slice1Manifest(
        cycle="v131",
        slice_id="slice-1",
        axis_ids=tuple(sorted(default_axes)),
    )
