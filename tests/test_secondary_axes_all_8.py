from __future__ import annotations

from pathlib import Path
import pytest
import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
YAML_BUNDLE_PATH = REPO_ROOT / "config" / "secondary_axes_all_8.yaml"

EXPECTED_AXES = {
    "INHYP_": "inflammation_hypoxia_integration",
    "INIFN_": "inflammation_interferon_integration",
    "INTNIL1_": "inflammation_tnf_il1_integration",
    "HYPCMP_": "hypoxia_cell_composition_integration",
    "IFNAP_": "interferon_antigen_presentation_integration",
    "REGINF_": "immune_regulation_inflammation_integration",
    "REGTME_": "immune_regulation_tumor_microenvironment_integration",
    "SYS_": "systemic_integration",
}


@pytest.fixture(scope="module")
def bundle_data() -> dict:
    assert YAML_BUNDLE_PATH.exists(), f"Missing YAML bundle: {YAML_BUNDLE_PATH}"
    with YAML_BUNDLE_PATH.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    assert isinstance(data, dict)
    return data


def _axis_by_prefix(bundle_data: dict, prefix: str) -> dict:
    for axis in bundle_data["secondary_axes"]:
        if axis["prefix"] == prefix:
            return axis
    raise KeyError(f"Secondary axis prefix not found: {prefix}")


def _eval_rule_condition(cond: dict, axis_state: dict | None) -> bool:
    if axis_state is None:
        return False
    state = axis_state.get("state")
    conf = axis_state.get("confidence", 0.0)
    if state in ("MIXED", "NOT_MEASURED"):
        return False
    if conf < cond.get("min_confidence", 0.0):
        return False
    if "state" in cond:
        return state == cond["state"]
    if "allowed_states" in cond:
        return state in cond["allowed_states"]
    return False


def evaluate_secondary_axis(axis: dict, upstream_inputs: dict[str, dict], defaults: dict) -> dict:
    required_axes = axis["upstream_axes"]
    measured_count = sum(
        1
        for ax in required_axes
        if ax in upstream_inputs and upstream_inputs[ax].get("state") not in (None, "NOT_MEASURED")
    )

    missing_policy = defaults["missing_data_policy"]
    is_pairwise = len(required_axes) == 2
    if is_pairwise and measured_count < missing_policy["pairwise_min_measured_axes"]:
        return {
            "prefix": axis["prefix"],
            "state": missing_policy["pairwise_partial_state"],
            "reason": missing_policy["pairwise_missing_reason"],
            "confidence": 0.0,
        }

    conflict_policy = defaults["conflict_policy"]
    conflicting_axes = [
        ax
        for ax in required_axes
        if ax in upstream_inputs and upstream_inputs[ax].get("state") == "MIXED"
    ]
    if conflicting_axes and len(required_axes) <= 3:
        action = conflict_policy["on_upstream_conflict"]
        resolved_state = "MIXED" if action == "DOWNGRADE_TO_MIXED" else action
        return {
            "prefix": axis["prefix"],
            "state": resolved_state,
            "conflict_policy_action": action,
            "conflict_sources": conflicting_axes,
            "confidence": conflict_policy["confidence_cap_on_conflict"],
        }

    for rule in axis["rules"]:
        if "conflict_trigger" in rule:
            min_conflicts = rule["conflict_trigger"]["min_conflicting_or_opposing_axes"]
            mixed_or_opposing = sum(
                1
                for ax in required_axes
                if ax in upstream_inputs and upstream_inputs[ax].get("state") in ("MIXED", "DOWN")
            )
            if mixed_or_opposing >= min_conflicts:
                return {
                    "prefix": axis["prefix"],
                    "rule_id": rule["rule_id"],
                    "phenotype": rule["output"]["phenotype"],
                    "state": rule["output"]["direction"],
                    "confidence": conflict_policy["confidence_cap_on_conflict"],
                }
            continue

        if "aggregation" in rule:
            agg = rule["aggregation"]
            if "min_active_axes" in agg:
                active_confs = [
                    upstream_inputs[ax]["confidence"]
                    for ax in required_axes
                    if ax in upstream_inputs
                    and upstream_inputs[ax].get("state") == agg["active_state"]
                    and upstream_inputs[ax].get("confidence", 0.0) >= agg["min_confidence"]
                ]
                if len(active_confs) >= agg["min_active_axes"]:
                    mean_conf = sum(active_confs) / len(active_confs)
                    return {
                        "prefix": axis["prefix"],
                        "rule_id": rule["rule_id"],
                        "phenotype": rule["output"]["phenotype"],
                        "state": rule["output"]["direction"],
                        "confidence": round(mean_conf * 0.88, 4),
                    }
            if "required_state_across_measured" in agg:
                baseline_confs = [
                    upstream_inputs[ax]["confidence"]
                    for ax in required_axes
                    if ax in upstream_inputs
                    and upstream_inputs[ax].get("state") == agg["required_state_across_measured"]
                    and upstream_inputs[ax].get("confidence", 0.0) >= agg["min_confidence"]
                ]
                if len(baseline_confs) >= agg["min_measured_axes"]:
                    return {
                        "prefix": axis["prefix"],
                        "rule_id": rule["rule_id"],
                        "phenotype": rule["output"]["phenotype"],
                        "state": rule["output"]["direction"],
                        "confidence": round(min(baseline_confs) * 0.90, 4),
                    }
            continue

        conditions = rule.get("conditions", {})
        if all(_eval_rule_condition(cond, upstream_inputs.get(ax)) for ax, cond in conditions.items()):
            matched_confs = [
                upstream_inputs[ax]["confidence"]
                for ax in conditions
                if ax in upstream_inputs and "confidence" in upstream_inputs[ax]
            ]
            base_conf = min(matched_confs) if matched_confs else 0.0
            factor = 0.95 if rule.get("mode") == "SYNERGISTIC_AMPLIFICATION" else 0.90
            return {
                "prefix": axis["prefix"],
                "rule_id": rule["rule_id"],
                "phenotype": rule["output"]["phenotype"],
                "state": rule["output"]["direction"],
                "confidence": round(base_conf * factor, 4),
            }

    return {
        "prefix": axis["prefix"],
        "state": "BASELINE",
        "confidence": 0.50,
    }


def test_all_eight_secondary_axes_present(bundle_data: dict) -> None:
    axes = bundle_data["secondary_axes"]
    prefixes = {ax["prefix"]: ax["id"] for ax in axes}
    assert prefixes == EXPECTED_AXES
    for ax in axes:
        assert len(ax["rules"]) >= 3
        rule_ids = [r["rule_id"] for r in ax["rules"]]
        assert all(rid.startswith(ax["prefix"]) for rid in rule_ids)


@pytest.mark.parametrize(
    ("prefix", "inputs", "expected_rule", "expected_phenotype"),
    [
        (
            "INHYP_",
            {"INF": {"state": "UP", "confidence": 0.80}, "HYP": {"state": "UP", "confidence": 0.75}},
            "INHYP_001",
            "HYPOXIC_INFLAMMATORY_SYNERGY",
        ),
        (
            "INIFN_",
            {"INF": {"state": "DOWN", "confidence": 0.70}, "IFN": {"state": "UP", "confidence": 0.85}},
            "INIFN_002",
            "CHRONIC_IFN_FEEDBACK_BRAKE",
        ),
        (
            "INTNIL1_",
            {
                "INF": {"state": "UP", "confidence": 0.90},
                "TNF": {"state": "UP", "confidence": 0.80},
                "IL1": {"state": "UP", "confidence": 0.78},
            },
            "INTNIL1_001",
            "DUAL_CYTOKINE_STORM_CASCADE",
        ),
        (
            "HYPCMP_",
            {"HYP": {"state": "UP", "confidence": 0.82}, "CMP": {"state": "BASELINE", "confidence": 0.70}},
            "HYPCMP_002",
            "CELL_INTRINSIC_HYPOXIC_RESPONSE",
        ),
        (
            "IFNAP_",
            {"IFN": {"state": "UP", "confidence": 0.85}, "AP": {"state": "DOWN", "confidence": 0.72}},
            "IFNAP_002",
            "IFN_RESISTANT_PRESENTATION_LOSS",
        ),
        (
            "REGINF_",
            {"REG": {"state": "UP", "confidence": 0.80}, "INF": {"state": "UP", "confidence": 0.76}},
            "REGINF_001",
            "COMPENSATED_RESTRAINED_INFLAMMATION",
        ),
        (
            "REGTME_",
            {
                "REG": {"state": "BASELINE", "confidence": 0.70},
                "CMP": {"state": "UP", "confidence": 0.84},
                "AP": {"state": "UP", "confidence": 0.79},
            },
            "REGTME_001",
            "INFLAMED_HOT_TME",
        ),
        (
            "SYS_",
            {
                "INF": {"state": "UP", "confidence": 0.80},
                "HYP": {"state": "UP", "confidence": 0.75},
                "IFN": {"state": "UP", "confidence": 0.85},
                "TNF": {"state": "UP", "confidence": 0.70},
                "IL1": {"state": "BASELINE", "confidence": 0.65},
                "CMP": {"state": "BASELINE", "confidence": 0.65},
                "AP": {"state": "BASELINE", "confidence": 0.65},
                "REG": {"state": "BASELINE", "confidence": 0.65},
            },
            "SYS_001",
            "SYSTEMIC_HYPERACTIVATION",
        ),
    ],
)
def test_secondary_axis_positive_rules(
    bundle_data: dict,
    prefix: str,
    inputs: dict[str, dict],
    expected_rule: str,
    expected_phenotype: str,
) -> None:
    axis = _axis_by_prefix(bundle_data, prefix)
    result = evaluate_secondary_axis(axis, inputs, bundle_data["defaults"])
    assert result["rule_id"] == expected_rule
    assert result["phenotype"] == expected_phenotype
    assert result["confidence"] > 0.0


def test_pairwise_not_measured_and_conflict_handling(bundle_data: dict) -> None:
    inhyp = _axis_by_prefix(bundle_data, "INHYP_")
    partial = evaluate_secondary_axis(
        inhyp,
        {"INF": {"state": "UP", "confidence": 0.80}, "HYP": {"state": "NOT_MEASURED", "confidence": 0.0}},
        bundle_data["defaults"],
    )
    assert partial["state"] == "NOT_MEASURED"
    assert partial["reason"] == "INSUFFICIENT_UPSTREAM_AXES"

    conflict = evaluate_secondary_axis(
        inhyp,
        {"INF": {"state": "MIXED", "confidence": 0.60}, "HYP": {"state": "UP", "confidence": 0.80}},
        bundle_data["defaults"],
    )
    assert conflict["state"] == "MIXED"
    assert conflict["conflict_policy_action"] == "DOWNGRADE_TO_MIXED"
    assert conflict["confidence"] == 0.50


def test_sys_homeostatic_and_discordant_paths(bundle_data: dict) -> None:
    sys_axis = _axis_by_prefix(bundle_data, "SYS_")
    homeostatic = evaluate_secondary_axis(
        sys_axis,
        {
            "INF": {"state": "BASELINE", "confidence": 0.70},
            "HYP": {"state": "BASELINE", "confidence": 0.75},
            "IFN": {"state": "BASELINE", "confidence": 0.80},
            "TNF": {"state": "BASELINE", "confidence": 0.72},
        },
        bundle_data["defaults"],
    )
    assert homeostatic["rule_id"] == "SYS_003"
    assert homeostatic["phenotype"] == "HOMEOSTATIC_BASELINE"

    discordant = evaluate_secondary_axis(
        sys_axis,
        {
            "INF": {"state": "UP", "confidence": 0.80},
            "HYP": {"state": "DOWN", "confidence": 0.75},
            "IFN": {"state": "MIXED", "confidence": 0.60},
            "TNF": {"state": "DOWN", "confidence": 0.70},
        },
        bundle_data["defaults"],
    )
    assert discordant["rule_id"] == "SYS_004"
    assert discordant["phenotype"] == "DISCORDANT_MULTI_AXIS"