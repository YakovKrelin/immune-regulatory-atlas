from __future__ import annotations

from hypothesis_engine_v0_1.secondary_axes import (
    evaluate_secondary_axis_rules,
    find_secondary_axis,
    load_secondary_axes_bundle,
)


def test_secondary_axes_bundle_evaluates_all_eight_prefixes():
    bundle = load_secondary_axes_bundle()
    assert bundle["bundle_id"] == "secondary_axes_full_01"

    upstream = {
        "INF": {"state": "UP", "confidence": 0.80},
        "HYP": {"state": "UP", "confidence": 0.75},
        "IFN": {"state": "UP", "confidence": 0.70},
        "TNF": {"state": "UP", "confidence": 0.72},
        "IL1": {"state": "UP", "confidence": 0.74},
        "CMP": {"state": "UP", "confidence": 0.78},
        "AP": {"state": "UP", "confidence": 0.76},
        "REG": {"state": "UP", "confidence": 0.70},
    }

    inhyp = evaluate_secondary_axis_rules(find_secondary_axis("INHYP_", bundle), upstream, bundle.get("defaults"))
    assert inhyp["rule_id"] == "INHYP_001"
    assert inhyp["phenotype"] == "HYPOXIC_INFLAMMATORY_SYNERGY"
    assert inhyp["confidence"] == 0.7125

    inifn = evaluate_secondary_axis_rules(find_secondary_axis("INIFN_", bundle), upstream, bundle.get("defaults"))
    assert inifn["rule_id"] == "INIFN_001"
    assert inifn["phenotype"] == "COORDINATED_TYPE1_INFLAMMATORY_BURST"

    intnil1 = evaluate_secondary_axis_rules(find_secondary_axis("INTNIL1_", bundle), upstream, bundle.get("defaults"))
    assert intnil1["rule_id"] == "INTNIL1_001"
    assert intnil1["phenotype"] == "DUAL_CYTOKINE_STORM_CASCADE"

    hypcmp = evaluate_secondary_axis_rules(find_secondary_axis("HYPCMP_", bundle), upstream, bundle.get("defaults"))
    assert hypcmp["rule_id"] == "HYPCMP_001"
    assert hypcmp["phenotype"] == "COMPOSITIONAL_MYELOID_HYPOXIA_SHIFT"

    ifnap = evaluate_secondary_axis_rules(find_secondary_axis("IFNAP_", bundle), upstream, bundle.get("defaults"))
    assert ifnap["rule_id"] == "IFNAP_001"
    assert ifnap["phenotype"] == "COUPLED_IFN_ANTIGEN_PRESENTATION"

    reginf = evaluate_secondary_axis_rules(find_secondary_axis("REGINF_", bundle), upstream, bundle.get("defaults"))
    assert reginf["rule_id"] == "REGINF_001"
    assert reginf["phenotype"] == "COMPENSATED_RESTRAINED_INFLAMMATION"

    regtme_all_up = evaluate_secondary_axis_rules(find_secondary_axis("REGTME_", bundle), upstream, bundle.get("defaults"))
    assert regtme_all_up["state"] == "BASELINE"
    assert regtme_all_up["confidence"] == 0.50

    regtme_upstream = dict(upstream, AP={"state": "DOWN", "confidence": 0.65})
    regtme = evaluate_secondary_axis_rules(find_secondary_axis("REGTME_", bundle), regtme_upstream, bundle.get("defaults"))
    assert regtme["rule_id"] == "REGTME_002"
    assert regtme["phenotype"] == "IMMUNOSUPPRESSED_EXCLUDED_TME"
    assert regtme["confidence"] == 0.585

    sys_res = evaluate_secondary_axis_rules(find_secondary_axis("SYS_", bundle), upstream, bundle.get("defaults"))
    assert sys_res["rule_id"] == "SYS_001"
    assert sys_res["phenotype"] == "SYSTEMIC_HYPERACTIVATION"


def test_secondary_axis_conflict_trigger_caps_confidence():
    bundle = load_secondary_axes_bundle()
    conflicting_upstream = {
        "INF": {"state": "DOWN", "confidence": 0.90},
        "HYP": {"state": "DOWN", "confidence": 0.85},
        "IFN": {"state": "UP", "confidence": 0.80},
        "TNF": {"state": "DOWN", "confidence": 0.80},
        "IL1": {"state": "UP", "confidence": 0.70},
        "CMP": {"state": "BASELINE", "confidence": 0.60},
        "AP": {"state": "BASELINE", "confidence": 0.60},
        "REG": {"state": "BASELINE", "confidence": 0.60},
    }
    res = evaluate_secondary_axis_rules(
        find_secondary_axis("SYS_", bundle),
        conflicting_upstream,
        bundle.get("defaults"),
    )
    assert res["rule_id"] == "SYS_004"
    assert res["state"] == "MIXED"
    assert res["confidence"] == 0.50
