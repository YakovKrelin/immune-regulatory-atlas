from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml


DEFAULT_SECONDARY_AXES_BUNDLE = (
    Path(__file__).resolve().parents[1] / "config" / "secondary_axes_all_8.yaml"
)


def load_secondary_axes_bundle(bundle_path: Path | str | None = None) -> dict[str, Any]:
    path = Path(bundle_path) if bundle_path is not None else DEFAULT_SECONDARY_AXES_BUNDLE
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid secondary axes YAML structure in {path}")
    return data


def get_secondary_axes(bundle: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    resolved = bundle if bundle is not None else load_secondary_axes_bundle()
    axes = resolved.get("secondary_axes")
    if not isinstance(axes, list):
        raise ValueError("Missing 'secondary_axes' list in bundle")
    return axes


def find_secondary_axis(
    prefix: str,
    bundle: dict[str, Any] | None = None,
) -> dict[str, Any]:
    for axis in get_secondary_axes(bundle):
        if axis.get("prefix") == prefix:
            return axis
    raise KeyError(f"Secondary axis prefix not found: {prefix}")


def _matches_condition(condition: dict[str, Any], axis_input: dict[str, Any] | None) -> bool:
    if not isinstance(axis_input, dict):
        return False
    state = axis_input.get("state")
    confidence = float(axis_input.get("confidence", 0.0))
    if state in ("MIXED", "NOT_MEASURED"):
        return False
    if confidence < float(condition.get("min_confidence", 0.0)):
        return False
    if "state" in condition:
        return state == condition["state"]
    if "allowed_states" in condition:
        return state in condition["allowed_states"]
    return False


def evaluate_secondary_axis_rules(
    axis: dict[str, Any],
    upstream_inputs: dict[str, dict[str, Any]],
    defaults: dict[str, Any] | None = None,
) -> dict[str, Any]:
    resolved_defaults = defaults or {}
    conflict_policy = resolved_defaults.get("conflict_policy", {})
    conflict_cap = float(conflict_policy.get("confidence_cap_on_conflict", 0.50))
    required_axes = list(axis.get("upstream_axes", []))
    prefix = axis.get("prefix", "")

    for rule in axis.get("rules", []):
        output = rule.get("output", {})
        if "conflict_trigger" in rule:
            min_conflicts = int(rule["conflict_trigger"].get("min_conflicting_or_opposing_axes", 2))
            opposing_count = sum(
                1
                for ax in required_axes
                if isinstance(upstream_inputs.get(ax), dict)
                and upstream_inputs[ax].get("state") in ("MIXED", "DOWN")
            )
            if opposing_count >= min_conflicts:
                return {
                    "prefix": prefix,
                    "rule_id": rule["rule_id"],
                    "phenotype": output.get("phenotype"),
                    "state": output.get("direction", "MIXED"),
                    "confidence": conflict_cap,
                }
            continue

        if "aggregation" in rule:
            agg = rule["aggregation"]
            if "min_active_axes" in agg:
                min_conf = float(agg.get("min_confidence", 0.0))
                active_state = agg.get("active_state", "UP")
                active_confs = [
                    float(upstream_inputs[ax]["confidence"])
                    for ax in required_axes
                    if isinstance(upstream_inputs.get(ax), dict)
                    and upstream_inputs[ax].get("state") == active_state
                    and float(upstream_inputs[ax].get("confidence", 0.0)) >= min_conf
                ]
                if len(active_confs) >= int(agg["min_active_axes"]):
                    mean_conf = sum(active_confs) / len(active_confs)
                    return {
                        "prefix": prefix,
                        "rule_id": rule["rule_id"],
                        "phenotype": output.get("phenotype"),
                        "state": output.get("direction"),
                        "confidence": round(mean_conf * 0.88, 4),
                    }
            if "required_state_across_measured" in agg:
                min_conf = float(agg.get("min_confidence", 0.0))
                req_state = agg["required_state_across_measured"]
                matched_confs = [
                    float(upstream_inputs[ax]["confidence"])
                    for ax in required_axes
                    if isinstance(upstream_inputs.get(ax), dict)
                    and upstream_inputs[ax].get("state") == req_state
                    and float(upstream_inputs[ax].get("confidence", 0.0)) >= min_conf
                ]
                if len(matched_confs) >= int(agg["min_measured_axes"]):
                    return {
                        "prefix": prefix,
                        "rule_id": rule["rule_id"],
                        "phenotype": output.get("phenotype"),
                        "state": output.get("direction"),
                        "confidence": round(min(matched_confs) * 0.90, 4),
                    }
            continue

        conditions = rule.get("conditions", {})
        if conditions and all(_matches_condition(cond, upstream_inputs.get(ax)) for ax, cond in conditions.items()):
            matched_confs = [
                float(upstream_inputs[ax]["confidence"])
                for ax in conditions
                if isinstance(upstream_inputs.get(ax), dict) and "confidence" in upstream_inputs[ax]
            ]
            base_conf = min(matched_confs) if matched_confs else 0.0
            factor = 0.95 if rule.get("mode") == "SYNERGISTIC_AMPLIFICATION" else 0.90
            return {
                "prefix": prefix,
                "rule_id": rule["rule_id"],
                "phenotype": output.get("phenotype"),
                "state": output.get("direction"),
                "confidence": round(base_conf * factor, 4),
            }

    return {
        "prefix": prefix,
        "state": "BASELINE",
        "confidence": 0.50,
    }