from __future__ import annotations

from src.workspace.context_builder import validate_context_payload

def create_context_record(payload: dict[str, object]) -> dict[str, object]:
    record = validate_context_payload(payload)
    return {
        "status": "ok",
        "digest": record.digest(),
        "record": record.to_dict(),
    }
