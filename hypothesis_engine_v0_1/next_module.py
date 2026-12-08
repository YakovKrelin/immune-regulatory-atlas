from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ModuleConfig:
    """Configuration parameters for evaluating evidence batches."""

    min_confidence: float = 0.0
    scale_factor: float = 1.0

    def __post_init__(self) -> None:
        if math.isnan(self.min_confidence) or not (0.0 <= self.min_confidence <= 1.0):
            raise ValueError(
                f"min_confidence must be between 0.0 and 1.0, got {self.min_confidence}"
            )
        if not math.isfinite(self.scale_factor) or self.scale_factor <= 0.0:
            raise ValueError(
                f"scale_factor must be a positive finite number, got {self.scale_factor}"
            )


def normalize_score(
    raw_score: float | None,
    confidence: float,
    config: ModuleConfig | None = None,
) -> float | None:
    """Return a confidence-weighted score or None when unmeasured or below threshold."""
    active_config = config if config is not None else ModuleConfig()
    if math.isnan(confidence) or not (0.0 <= confidence <= 1.0):
        raise ValueError(f"confidence must be between 0.0 and 1.0, got {confidence}")
    if confidence < active_config.min_confidence:
        return None
    if raw_score is None:
        return None
    if not math.isfinite(raw_score):
        raise ValueError(f"raw_score must be a finite number when provided, got {raw_score}")
    return raw_score * confidence * active_config.scale_factor