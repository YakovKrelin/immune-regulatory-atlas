from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from hypothesis_engine_v0_1.engine import DataStatus, _resolve_status_precedence
from hypothesis_engine_v0_1.scoring_rules import (
    ScoringPolicy,
    calculate_conflict_penalty,
    policy_from_rules_bundle,
)
import rules_loader as rl_mod
from rules_loader import (
    RulesValidationError,
    _parse_status_precedence,
    _parse_target_mode_precedence,
    compute_rules_bundle_hash,
    load_rules_bundle,
)


def test_policy_from_rules_bundle_applies_spec_and_overrides() -> None:
    bundle = SimpleNamespace(
        scoring_policy=SimpleNamespace(
            source_weights={"perturbation": 2.0, "observational": 0.5},
            default_source_weight=0.75,
            conflict_penalty_factor=0.25,
            min_support_threshold=0.6,
        )
    )

    policy = policy_from_rules_bundle(
        bundle,
        source_weights={"observational": 0.9},
        min_support_threshold=0.4,
    )
    assert isinstance(policy, ScoringPolicy)
    assert policy.source_weights == {"perturbation": 2.0, "observational": 0.9}
    assert policy.default_source_weight == 0.75
    assert policy.conflict_penalty_factor == 0.25
    assert policy.min_support_threshold == 0.4
    assert calculate_conflict_penalty(0.4, 0.5, policy.conflict_penalty_factor) == pytest.approx(0.1)


def test_parse_target_mode_precedence_rejects_invalid_and_duplicates() -> None:
    assert _parse_target_mode_precedence(None) == ("hard_abstention", "weak_inference")
    assert _parse_target_mode_precedence(["weak_inference", "hard_abstention"]) == (
        "weak_inference",
        "hard_abstention",
    )

    with pytest.raises((RulesValidationError, rl_mod.RulesValidationError)):
        _parse_target_mode_precedence(["invalid_mode"])

    with pytest.raises((RulesValidationError, rl_mod.RulesValidationError)):
        _parse_target_mode_precedence(["hard_abstention", "hard_abstention"])


def test_bundle_hash_changes_when_scoring_policy_changes(tmp_path) -> None:
    repo_rules = Path(__file__).resolve().parents[1] / "rules"
    if not repo_rules.is_dir():
        pytest.skip("Default rules directory not present")

    target_dir = tmp_path / "rules"
    target_dir.mkdir(parents=True, exist_ok=True)
    for child in repo_rules.iterdir():
        if child.is_file():
            (target_dir / child.name).write_text(child.read_text(encoding="utf-8"), encoding="utf-8")

    b1 = load_rules_bundle(target_dir)
    main_yaml = target_dir / "il6_hypoxia_macrophage.yaml"
    original_text = main_yaml.read_text(encoding="utf-8")
    if "min_support_threshold:" in original_text:
        mutated = original_text.replace("min_support_threshold: 0.5", "min_support_threshold: 0.85", 1)
        if mutated == original_text:
            pytest.skip("min_support_threshold literal not found for mutation check")
        main_yaml.write_text(mutated, encoding="utf-8")
        b2 = load_rules_bundle(target_dir)
        assert compute_rules_bundle_hash(b1) != compute_rules_bundle_hash(b2)


def test_parse_status_precedence_and_bundle_override() -> None:
    parsed = _parse_status_precedence(["supported", "contradicted", "compatible"])
    assert parsed["supported"] > parsed["contradicted"] > parsed["compatible"]

    with pytest.raises((RulesValidationError, rl_mod.RulesValidationError)):
        _parse_status_precedence(["not_a_real_status"])

    with pytest.raises((RulesValidationError, rl_mod.RulesValidationError)):
        _parse_status_precedence(["supported", "supported"])

    bundle = SimpleNamespace(status_precedence={"supported": 99, "contradicted": 1})
    resolved = _resolve_status_precedence(bundle)
    assert resolved[DataStatus.SUPPORTED] == 99
    assert resolved[DataStatus.CONTRADICTED] == 1
