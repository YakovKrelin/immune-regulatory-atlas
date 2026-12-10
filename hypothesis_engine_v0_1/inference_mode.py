from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

EvidenceTier = Literal["LOW", "MODERATE", "HIGH"]
InferenceMode = Literal["weak", "partial_conditional", "conditional", "abstain"]

TIER_TO_INFERENCE_MODE: dict[str, InferenceMode] = {
    "LOW": "weak",
    "MODERATE": "partial_conditional",
    "HIGH": "conditional",
}


class InferenceMappingError(ValueError):
    """Raised when an evidence tier cannot be mapped to an inference mode."""


@dataclass(frozen=True)
class InferenceDecision:
    """Resolved inference mode and abstention state for a given evidence tier."""

    tier: EvidenceTier
    inference_mode: InferenceMode
    abstained: bool


def resolve_inference_mode(tier: object, *, abstain: bool = False) -> InferenceDecision:
    """Map an evidence tier ('LOW', 'MODERATE', 'HIGH') to a deterministic InferenceMode."""
    if not isinstance(tier, str):
        raise InferenceMappingError(f"Tier must be a string, got {type(tier).__name__}")

    normalized_tier = tier.strip().upper()
    if normalized_tier not in TIER_TO_INFERENCE_MODE:
        raise InferenceMappingError(
            f"Unsupported tier '{tier}'; expected one of {sorted(TIER_TO_INFERENCE_MODE)}"
        )

    typed_tier: EvidenceTier = normalized_tier  # type: ignore[assignment]
    if abstain:
        return InferenceDecision(
            tier=typed_tier,
            inference_mode="abstain",
            abstained=True,
        )

    mode: InferenceMode = TIER_TO_INFERENCE_MODE[typed_tier]
    return InferenceDecision(
        tier=typed_tier,
        inference_mode=mode,
        abstained=False,
    )
