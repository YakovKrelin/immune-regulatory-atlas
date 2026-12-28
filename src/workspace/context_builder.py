from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math

REQUIRED_FIELDS = (
    "organism",
    "cell_type",
    "cell_state",
    "tissue",
    "stimulus",
    "timepoint",
    "dose",
    "measurement_level",
    "control",
)

@dataclass(frozen=True)
class ContextBuilderRecord:
    organism: str
    cell_type: str
    cell_state: str
    tissue: str
    stimulus: str
    timepoint: str
    dose: float
    measurement_level: str
    control: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def digest(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

def validate_context_payload(payload: dict[str, object]) -> ContextBuilderRecord:
    missing = [k for k in REQUIRED_FIELDS if k not in payload]
    if missing:
        raise ValueError(f"Missing required context fields: {missing}")
    str_values: dict[str, str] = {}
    for field in REQUIRED_FIELDS:
        if field == "dose":
            continue
        val = payload[field]
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Invalid string field {field!r}")
        str_values[field] = val.strip()
    dose_raw = payload["dose"]
    if isinstance(dose_raw, bool) or not isinstance(dose_raw, (int, float)):
        raise ValueError("dose must be a finite number")
    dose_val = float(dose_raw)
    if not math.isfinite(dose_val) or dose_val < 0.0:
        raise ValueError("dose must be non-negative and finite")
    return ContextBuilderRecord(
        organism=str_values["organism"],
        cell_type=str_values["cell_type"],
        cell_state=str_values["cell_state"],
        tissue=str_values["tissue"],
        stimulus=str_values["stimulus"],
        timepoint=str_values["timepoint"],
        dose=dose_val,
        measurement_level=str_values["measurement_level"],
        control=str_values["control"],
    )
