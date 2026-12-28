from __future__ import annotations

from src.workspace.hypothesis_engine import validate_hypothesis_payload

def evaluate_hypothesis_payload(payload: dict[str, object]) -> dict[str, object]:
    spec = validate_hypothesis_payload(payload)
    return {
        "status": "ok",
        "digest": spec.digest(),
        "hypothesis": spec.to_dict(),
    }
