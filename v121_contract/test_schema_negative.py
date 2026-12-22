import json
import sys
from pathlib import Path

try:
    import pytest
except ImportError:  # pragma: no cover
    pytest = None

try:
    import jsonschema
    from jsonschema import Draft202012Validator
except ImportError:
    jsonschema = None
    Draft202012Validator = None
    if pytest is not None:
        pytest.skip("jsonschema not installed in current Python environment", allow_module_level=True)

repo = Path(".")
schema_path = repo / "biological_case.schema.json"
if not schema_path.exists():
    matches = list(repo.rglob("biological_case.schema.json"))
    if not matches:
        print("FAIL: biological_case.schema.json not found")
        sys.exit(1)
    schema_path = matches[0]

schema = json.loads(schema_path.read_text(encoding="utf-8-sig"))
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)

# Build minimal negative cases by mutating required/era invariants
negative_cases = [
    ("missing_schema_era", {}),
    ("wrong_era_type", {"schema_era": 121}),
    ("invalid_axis_type", {"schema_era": "v121", "axes": "invalid"}),
]

failures = []
for name, payload in negative_cases:
    errors = list(validator.iter_errors(payload))
    if not errors:
        failures.append(f"{name}: expected schema rejection, got valid")

if failures:
    for f in failures:
        print("FAIL:", f)
    sys.exit(1)

print(f"PASS: Draft 2020-12 meta-check + {len(negative_cases)} negative cases rejected")

def test_negative_schema_cases_defined():
    assert Draft202012Validator is not None
    assert len(negative_cases) >= 3
