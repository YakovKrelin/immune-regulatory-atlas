from __future__ import annotations

from src.workspace.data_upload import validate_upload_bytes

def ingest_upload_payload(filename: str, raw_bytes: bytes) -> dict[str, object]:
    batch = validate_upload_bytes(filename, raw_bytes)
    return {
        "status": "ok",
        "batch": batch.to_dict(),
    }
