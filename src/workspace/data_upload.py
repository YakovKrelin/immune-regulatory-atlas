from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import hashlib
import io
import json

SUPPORTED_FORMATS = (".csv", ".tsv", ".jsonl")
REQUIRED_UPLOAD_COLUMNS = ("sample_id", "target", "value", "unit")

@dataclass(frozen=True)
class DataUploadBatch:
    filename: str
    file_format: str
    row_count: int
    content_sha256: str
    columns: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["columns"] = list(self.columns)
        return data

def _validate_filename(filename: str) -> str:
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("filename must be a non-empty string")
    clean = filename.strip()
    if "/" in clean or "\\" in clean or ".." in clean:
        raise ValueError("filename must not contain path separators or traversal")
    lower = clean.lower()
    matched = [ext for ext in SUPPORTED_FORMATS if lower.endswith(ext)]
    if not matched:
        raise ValueError(f"Unsupported upload format for {clean!r}")
    return matched[0]

def validate_upload_bytes(filename: str, raw_bytes: bytes) -> DataUploadBatch:
    fmt = _validate_filename(filename)
    if not isinstance(raw_bytes, (bytes, bytearray)) or len(raw_bytes) == 0:
        raise ValueError("upload payload must be non-empty bytes")
    raw = bytes(raw_bytes)
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError("UTF-8 BOM is not allowed in upload payload")
    text = raw.decode("utf-8")
    rows: list[dict[str, str]] = []
    columns: tuple[str, ...] = ()
    if fmt in (".csv", ".tsv"):
        delim = "," if fmt == ".csv" else "\t"
        reader = csv.DictReader(io.StringIO(text), delimiter=delim)
        if not reader.fieldnames:
            raise ValueError("Missing header row")
        columns = tuple(c.strip() for c in reader.fieldnames if c is not None)
        rows = [r for r in reader]
    else:
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            obj = json.loads(stripped)
            if not isinstance(obj, dict):
                raise ValueError("JSONL lines must be JSON objects")
            rows.append({str(k): str(v) for k, v in obj.items()})
        if rows:
            columns = tuple(sorted({k for r in rows for k in r.keys()}))
    if not rows:
        raise ValueError("Upload payload contains zero data rows")
    missing_cols = [c for c in REQUIRED_UPLOAD_COLUMNS if c not in columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    digest = hashlib.sha256(raw).hexdigest()
    return DataUploadBatch(
        filename=filename.strip(),
        file_format=fmt,
        row_count=len(rows),
        content_sha256=digest,
        columns=columns,
    )
