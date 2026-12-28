import pytest

from src.workspace.data_upload import validate_upload_bytes
from src.workspace.data_upload_api import ingest_upload_payload

def test_data_upload_csv_valid() -> None:
    payload = b"sample_id,target,value,unit\nS1,IFNG,12.5,pg_ml\nS2,TNF,4.1,pg_ml\n"
    res = ingest_upload_payload("cohort.csv", payload)
    assert res["status"] == "ok"
    assert res["batch"]["row_count"] == 2
    assert res["batch"]["file_format"] == ".csv"

def test_data_upload_jsonl_valid() -> None:
    payload = (
        b'{"sample_id":"S1","target":"IFNG","value":12.5,"unit":"pg_ml"}\n'
    )
    res = ingest_upload_payload("cohort.jsonl", payload)
    assert res["status"] == "ok"
    assert res["batch"]["row_count"] == 1

def test_data_upload_rejects_path_traversal() -> None:
    payload = b"sample_id,target,value,unit\nS1,IFNG,1.0,nM\n"
    with pytest.raises(ValueError):
        validate_upload_bytes("../cohort.csv", payload)

def test_data_upload_rejects_missing_columns() -> None:
    payload = b"sample_id,target\nS1,IFNG\n"
    with pytest.raises(ValueError):
        validate_upload_bytes("bad.csv", payload)
