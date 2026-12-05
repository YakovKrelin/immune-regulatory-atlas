"""Validation helpers for immune regulatory rule bundles."""

from __future__ import annotations

from typing import Mapping, Sequence

REQUIRED_BUNDLE_KEYS = ("bundle_id", "version", "rules")
REQUIRED_RULE_KEYS = ("rule_id", "target", "polarity")
VALID_POLARITIES = frozenset({"ACTIVATING", "INHIBITING", "NEUTRAL"})


def validate_rule_bundle(bundle: Mapping[str, object]) -> list[str]:
    """Return validation issues for a rule bundle mapping; empty means valid."""
    issues: list[str] = []

    for key in REQUIRED_BUNDLE_KEYS:
        if key not in bundle or bundle[key] in (None, ""):
            issues.append(f"Missing or empty bundle field: {key}")

    raw_rules = bundle.get("rules")
    if not isinstance(raw_rules, Sequence) or isinstance(raw_rules, (str, bytes)) or len(raw_rules) == 0:
        issues.append("Bundle 'rules' must be a non-empty sequence.")
        return issues

    seen_rule_ids: set[str] = set()
    for idx, rule in enumerate(raw_rules):
        if not isinstance(rule, Mapping):
            issues.append(f"Rule at index {idx} must be a mapping.")
            continue

        for rkey in REQUIRED_RULE_KEYS:
            if rkey not in rule or str(rule[rkey]).strip() == "":
                issues.append(f"Rule at index {idx} missing field: {rkey}")

        rule_id = str(rule.get("rule_id", "")).strip()
        if rule_id:
            if rule_id in seen_rule_ids:
                issues.append(f"Duplicate rule_id: {rule_id}")
            seen_rule_ids.add(rule_id)

        polarity = str(rule.get("polarity", "")).strip().upper()
        if polarity and polarity not in VALID_POLARITIES:
            issues.append(f"Invalid polarity '{polarity}' in rule '{rule_id or idx}'.")

    return issues
