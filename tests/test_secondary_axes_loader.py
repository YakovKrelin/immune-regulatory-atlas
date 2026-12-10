from __future__ import annotations

from pathlib import Path
import pytest

from hypothesis_engine_v0_1.secondary_axes import (
    DEFAULT_SECONDARY_AXES_BUNDLE,
    _matches_condition,
    evaluate_secondary_axis_rules,
    find_secondary_axis,
    get_secondary_axes,
    load_secondary_axes_bundle,
)


def test_load_default_secondary_axes_bundle_and_axes() -> None:
    assert DEFAULT_SECONDARY_AXES_BUNDLE.exists()
    bundle = load_secondary_axes_bundle()
    axes = get_secondary_axes(bundle)
    assert len(axes) == 8


def test_get_secondary_axes_default_bundle() -> None:
    axes = get_secondary_axes()
    assert len(axes) == 8


def test_load_secondary_axes_bundle_invalid_root_raises(tmp_path: Path) -> None:
    bad_yaml = tmp_path / "invalid_root.yaml"
    bad_yaml.write_text("- not_a_mapping\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid secondary axes YAML structure"):
        load_secondary_axes_bundle(bad_yaml)


def test_get_secondary_axes_missing_list_raises() -> None:
    with pytest.raises(ValueError, match="Missing 'secondary_axes' list"):
        get_secondary_axes({})


def test_find_secondary_axis_found_and_missing() -> None:
    axis = find_secondary_axis("INHYP_")
    assert axis["prefix"] == "INHYP_"

    with pytest.raises(KeyError, match="Secondary axis prefix not found: UNKNOWN_"):
        find_secondary_axis("UNKNOWN_")


def test_matches_condition_branches() -> None:
    assert _matches_condition({"state": "UP", "min_confidence": 0.6}, None) is False
    assert _matches_condition({"state": "UP", "min_confidence": 0.6}, {"state": "MIXED", "confidence": 0.9}) is False
    assert _matches_condition({"state": "UP", "min_confidence": 0.8}, {"state": "UP", "confidence": 0.5}) is False
    assert _matches_condition({"state": "UP", "min_confidence": 0.6}, {"state": "UP", "confidence": 0.7}) is True
    assert _matches_condition({"allowed_states": ["BASELINE", "DOWN"], "min_confidence": 0.5}, {"state": "DOWN", "confidence": 0.6}) is True
    assert _matches_condition({"min_confidence": 0.5}, {"state": "UP", "confidence": 0.6}) is False


def test_evaluate_secondary_axis_rules_all_paths() -> None:
    defaults = {"conflict_policy": {"confidence_cap_on_conflict": 0.50}}

    # Synergistic direct rule (INHYP_001)
    inhyp_axis = find_secondary_axis("INHYP_")
    res_syn = evaluate_secondary_axis_rules(
        inhyp_axis,
        {"INF": {"state": "UP", "confidence": 0.80}, "HYP": {"state": "UP", "confidence": 0.75}},
        defaults,
    )
    assert res_syn["rule_id"] == "INHYP_001"
    assert res_syn["confidence"] == round(0.75 * 0.95, 4)

    # Non-synergistic direct rule (INIFN_002 -> 0.90 factor)
    inifn_axis = find_secondary_axis("INIFN_")
    res_nonsyn = evaluate_secondary_axis_rules(
        inifn_axis,
        {"INF": {"state": "DOWN", "confidence": 0.70}, "IFN": {"state": "UP", "confidence": 0.85}},
        defaults,
    )
    assert res_nonsyn["rule_id"] == "INIFN_002"
    assert res_nonsyn["confidence"] == round(0.70 * 0.90, 4)

    # Conflict trigger rule (SYS_004)
    sys_axis = find_secondary_axis("SYS_")
    res_conflict = evaluate_secondary_axis_rules(
        sys_axis,
        {
            "INF": {"state": "DOWN", "confidence": 0.70},
            "HYP": {"state": "DOWN", "confidence": 0.70},
            "IFN": {"state": "UP", "confidence": 0.80},
            "TNF": {"state": "UP", "confidence": 0.80},
            "IL1": {"state": "UP", "confidence": 0.80},
        },
        defaults,
    )
    assert res_conflict["rule_id"] == "SYS_004"
    assert res_conflict["confidence"] == 0.50

    # Min active axes aggregation (SYS_001)
    res_agg_active = evaluate_secondary_axis_rules(
        sys_axis,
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
        defaults,
    )
    assert res_agg_active["rule_id"] == "SYS_001"
    assert res_agg_active["confidence"] == round(((0.80 + 0.75 + 0.85 + 0.70) / 4) * 0.88, 4)

    # Required state across measured aggregation (SYS_003)
    res_agg_base = evaluate_secondary_axis_rules(
        sys_axis,
        {
            "INF": {"state": "BASELINE", "confidence": 0.60},
            "HYP": {"state": "BASELINE", "confidence": 0.65},
            "IFN": {"state": "BASELINE", "confidence": 0.70},
            "TNF": {"state": "BASELINE", "confidence": 0.62},
        },
        defaults,
    )
    assert res_agg_base["rule_id"] == "SYS_003"
    assert res_agg_base["confidence"] == round(0.60 * 0.90, 4)

    # Fallback default baseline when no rule matches
    res_default = evaluate_secondary_axis_rules(
        inhyp_axis,
        {"INF": {"state": "BASELINE", "confidence": 0.40}, "HYP": {"state": "BASELINE", "confidence": 0.40}},
    )
    assert res_default == {"prefix": "INHYP_", "state": "BASELINE", "confidence": 0.50}

def test_evaluate_secondary_axis_min_active_axes_not_met_falls_through() -> None:
    sys_axis = find_secondary_axis("SYS_")
    # Only 1 UP axis (below min_active_axes=4) and mixed states so conflict/aggregations do not trigger
    res = evaluate_secondary_axis_rules(
        sys_axis,
        {
            "INF": {"state": "UP", "confidence": 0.90},
            "HYP": {"state": "BASELINE", "confidence": 0.50},
            "IFN": {"state": "BASELINE", "confidence": 0.50},
            "TNF": {"state": "BASELINE", "confidence": 0.50},
        },
        {"conflict_policy": {"confidence_cap_on_conflict": 0.50}},
    )
    assert res == {"prefix": "SYS_", "state": "BASELINE", "confidence": 0.50}
