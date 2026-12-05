"""Branch-complete tests for rule_bundle_validator."""

from __future__ import annotations

from src.rule_bundle_validator import validate_rule_bundle


def test_validate_valid_bundle() -> None:
    bundle = {
        "bundle_id": "ira-bundle-01",
        "version": "1.0.0",
        "rules": [
            {"rule_id": "R1", "target": "FOXP3", "polarity": "activating"},
            {"rule_id": "R2", "target": "IL2RA", "polarity": "INHIBITING"},
        ],
    }
    assert validate_rule_bundle(bundle) == []


def test_validate_missing_fields_and_invalid_rules_container() -> None:
    issues = validate_rule_bundle({"rules": "not-a-sequence"})
    assert any("bundle_id" in item for item in issues)
    assert any("version" in item for item in issues)
    assert any("non-empty sequence" in item for item in issues)


def test_validate_rule_entry_branches() -> None:
    bundle = {
        "bundle_id": "ira-bundle-02",
        "version": "1.0.0",
        "rules": [
            "bad-entry",
            {"rule_id": "R1", "target": "STAT3", "polarity": "NEUTRAL"},
            {"rule_id": "R1", "target": "", "polarity": "UNKNOWN"},
            {"target": "TBX21", "polarity": "ACTIVATING"},
        ],
    }
    issues = validate_rule_bundle(bundle)
    assert any("index 0 must be a mapping" in item for item in issues)
    assert any("Duplicate rule_id: R1" in item for item in issues)
    assert any("missing field: target" in item for item in issues)
    assert any("Invalid polarity 'UNKNOWN'" in item for item in issues)
    assert any("index 3 missing field: rule_id" in item for item in issues)
