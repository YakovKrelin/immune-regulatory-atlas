import pytest
from pydantic import ValidationError

from hypothesis_engine_v0_1.scoring_rules import (
    ScoringPolicy,
    WeightedObservation,
    evaluate_weighted_hypothesis,
)


def test_empty_observations_returns_zero_trace() -> None:
    trace = evaluate_weighted_hypothesis([])
    assert trace.raw_support == 0.0
    assert trace.raw_contradict == 0.0
    assert trace.conflict_penalty == 0.0
    assert trace.net_score == 0.0
    assert trace.passed_threshold is False
    assert trace.triggered_rules == ["empty_observations"]
    assert trace.contributions == []


def test_support_neutral_and_contradict_with_conflict_penalty() -> None:
    policy = ScoringPolicy(
        source_weights={"assay": 2.0, "literature": 1.0},
        default_source_weight=1.0,
        conflict_penalty_factor=0.5,
        min_support_threshold=0.2,
    )
    observations = [
        WeightedObservation(
            observation_id="obs-1",
            direction="support",
            confidence=0.8,
            source_type="assay",
        ),
        WeightedObservation(
            observation_id="obs-2",
            direction="contradict",
            confidence=0.6,
            source_type="literature",
        ),
        WeightedObservation(
            observation_id="obs-3",
            direction="neutral",
            confidence=0.9,
            source_type="other",
        ),
    ]

    trace = evaluate_weighted_hypothesis(observations, policy=policy)
    assert trace.raw_support == pytest.approx(1.6)
    assert trace.raw_contradict == pytest.approx(0.6)
    assert trace.conflict_penalty == pytest.approx(0.3)
    assert trace.net_score == pytest.approx(0.7 / 4.0)
    assert trace.passed_threshold is False
    assert "conflict_penalty_applied" in trace.triggered_rules
    assert "threshold_failed" in trace.triggered_rules


def test_threshold_passed_and_zero_total_weight() -> None:
    policy = ScoringPolicy(
        source_weights={"zero_src": 0.0},
        default_source_weight=0.0,
        min_support_threshold=0.0,
    )
    observations = [
        WeightedObservation(
            observation_id="obs-zero",
            direction="support",
            confidence=1.0,
            source_type="zero_src",
        )
    ]

    trace = evaluate_weighted_hypothesis(observations, policy=policy)
    assert trace.net_score == 0.0
    assert trace.passed_threshold is True
    assert "threshold_passed" in trace.triggered_rules
    assert "conflict_penalty_applied" not in trace.triggered_rules


def test_validation_rejects_invalid_confidence_and_weights() -> None:
    with pytest.raises(ValidationError):
        WeightedObservation(
            observation_id="bad-obs",
            direction="support",
            confidence=1.5,
            source_type="assay",
        )

    with pytest.raises(ValidationError):
        ScoringPolicy(default_source_weight=-0.2)
def test_scoring_policy_from_rules_bundle_and_evaluate_with_bundle() -> None:
    from types import SimpleNamespace
    from hypothesis_engine_v0_1.scoring_rules import (
        ScoringPolicy,
        WeightedObservation,
        evaluate_weighted_hypothesis,
        scoring_policy_from_rules_bundle,
    )

    assert scoring_policy_from_rules_bundle(SimpleNamespace()) == ScoringPolicy()

    bundle_with_spec = SimpleNamespace(
        scoring_policy=SimpleNamespace(
            source_weights={"assay": 2.0},
            default_source_weight=1.0,
            conflict_penalty_factor=0.5,
            min_support_threshold=0.4,
        )
    )
    resolved = scoring_policy_from_rules_bundle(bundle_with_spec)
    assert resolved.source_weights == {"assay": 2.0}
    assert resolved.min_support_threshold == pytest.approx(0.4)

    obs = [
        WeightedObservation(
            observation_id="obs-bundle-1",
            direction="support",
            confidence=0.9,
            source_type="assay",
        )
    ]
    trace = evaluate_weighted_hypothesis(obs, rules_bundle=bundle_with_spec)
    assert trace.passed_threshold is True
    assert trace.net_score == pytest.approx(0.9)

def test_zero_confidence_and_zero_weight_avoid_conflict_penalty():
    from hypothesis_engine_v0_1.scoring_rules import (
        ScoringPolicy,
        WeightedObservation,
        evaluate_weighted_hypothesis,
    )

    policy = ScoringPolicy(
        source_weights={"zero_src": 0.0, "perturbation": 1.0},
        conflict_penalty_factor=0.5,
        min_support_threshold=0.5,
    )
    obs_list = [
        WeightedObservation(
            observation_id="obs_zero_conf",
            direction="support",
            confidence=0.0,
            source_type="perturbation",
        ),
        WeightedObservation(
            observation_id="obs_zero_weight",
            direction="contradict",
            confidence=0.9,
            source_type="zero_src",
        ),
    ]

    trace = evaluate_weighted_hypothesis(obs_list, policy=policy)

    assert trace.raw_support == pytest.approx(0.0)
    assert trace.raw_contradict == pytest.approx(0.0)
    assert trace.conflict_penalty == pytest.approx(0.0)
    assert trace.net_score == pytest.approx(0.0)
    assert trace.passed_threshold is False


def test_conflict_penalty_equal_asymmetric_and_factor_extremes():
    from hypothesis_engine_v0_1.scoring_rules import calculate_conflict_penalty

    assert calculate_conflict_penalty(0.8, 0.8, 0.5) == pytest.approx(0.4)
    assert calculate_conflict_penalty(0.9, 0.3, 0.5) == pytest.approx(0.15)
    assert calculate_conflict_penalty(0.7, 0.4, 0.0) == pytest.approx(0.0)
    assert calculate_conflict_penalty(0.7, 0.4, 1.0) == pytest.approx(0.4)


def test_neutral_direction_contributes_zero_and_policy_overrides_bundle():
    from hypothesis_engine_v0_1.scoring_rules import (
        ScoringPolicy,
        WeightedObservation,
        compute_observation_contribution,
        evaluate_weighted_hypothesis,
    )

    policy = ScoringPolicy(
        source_weights={"assay": 2.0},
        conflict_penalty_factor=0.5,
        min_support_threshold=0.5,
    )
    neutral_obs = WeightedObservation(
        observation_id="obs_neutral",
        direction="neutral",
        confidence=1.0,
        source_type="assay",
    )

    contrib = compute_observation_contribution(neutral_obs, policy)
    assert contrib.applied_weight == pytest.approx(2.0)
    assert contrib.signed_contribution == pytest.approx(0.0)

    trace = evaluate_weighted_hypothesis(
        [neutral_obs],
        policy=policy,
        rules_bundle={"ignored": True},
    )
    assert trace.raw_support == pytest.approx(0.0)
    assert trace.raw_contradict == pytest.approx(0.0)
    assert trace.conflict_penalty == pytest.approx(0.0)
    assert trace.net_score == pytest.approx(0.0)
    assert trace.passed_threshold is False
