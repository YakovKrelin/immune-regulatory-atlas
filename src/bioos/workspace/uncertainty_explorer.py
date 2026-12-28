"""Inspects aleatoric and epistemic uncertainty states and maps abstention/conditional boundaries."""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import json
from typing import Any


@dataclass
class UncertaintyExplorer:
    """Controller/state helper for uncertainty explorer."""

    state: dict[str, Any] = field(default_factory=dict)

    def validate_payload(self, payload: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        if not isinstance(payload, dict) or not payload:
            errors.append("payload must be a non-empty dict")
        return errors

    def apply(self, payload: dict[str, Any]) -> dict[str, Any]:
        errors = self.validate_payload(payload)
        if errors:
            raise ValueError("; ".join(errors))
        merged = dict(self.state)
        merged.update(payload)
        self.state = merged
        digest = sha256(
            json.dumps(self.state, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return {"module": "uncertainty_explorer", "digest": digest, "keys": sorted(self.state.keys())}
