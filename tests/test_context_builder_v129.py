import pytest

from src.workspace.context_builder import REQUIRED_FIELDS, validate_context_payload
from src.workspace.context_builder_api import create_context_record

def _valid_payload() -> dict[str, object]:
    return {
        "organism": "Homo sapiens",
        "cell_type": "CD8 T cell",
        "cell_state": "activated",
        "tissue": "PBMC",
        "stimulus": "IFNG",
        "timepoint": "6h",
        "dose": 10.0,
        "measurement_level": "mRNA",
        "control": "vehicle_PBS",
    }

def test_context_builder_valid_and_deterministic() -> None:
    res_a = create_context_record(_valid_payload())
    res_b = create_context_record(_valid_payload())
    assert res_a["status"] == "ok"
    assert res_a["digest"] == res_b["digest"]
    assert tuple(res_a["record"].keys()) == REQUIRED_FIELDS

@pytest.mark.parametrize("bad_dose", [-1.0, float("nan"), float("inf"), True, "10"])
def test_context_builder_rejects_invalid_dose(bad_dose: object) -> None:
    payload = _valid_payload()
    payload["dose"] = bad_dose
    with pytest.raises(ValueError):
        validate_context_payload(payload)

def test_context_builder_rejects_missing_field() -> None:
    payload = _valid_payload()
    payload.pop("control")
    with pytest.raises(ValueError):
        create_context_record(payload)
