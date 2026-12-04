from __future__ import annotations

from immune_regulatory_atlas.axis_completeness import (
    EXPECTED_AXES,
    evaluate_axis_completeness,
    load_recommended_96_factors,
)


def test_load_recommended_96_factors_structure() -> None:
    schema = load_recommended_96_factors()
    assert tuple(schema.keys()) == EXPECTED_AXES
    assert sum(len(v) for v in schema.values()) == 96


def test_evaluate_axis_completeness_mixed_statuses_and_tiers() -> None:
    obs = {
        # High coverage on inflammation_core_rules (9/12 = 0.75 -> HIGH)
        "IL6": "UP",
        "TNF": "UP",
        "IL1B": "UP",
        "IL1A": "DOWN",
        "IL10": "UP",
        "TGFB1": "UNCHANGED",
        "CXCL8": "UP",
        "CCL2": "UP",
        "CD68": "UP",
        "CD163": "NOT_MEASURED",
        "CD206": None,
        # NFKBIA omitted -> missing_count += 1
        # Moderate coverage on interferon_response_rules (6/12 = 0.50 -> MODERATE)
        "IFNA": "UP",
        "IFNB": "UP",
        "IFNG": "UP",
        "STAT1": "UP",
        "IRF7": "UP",
        "MX1": "UP",
        "ISG15": "NOT_MEASURED",
    }

    report = evaluate_axis_completeness(obs)
    assert report.total_slots == 96

    infl = report.axes["inflammation_core_rules"]
    assert infl.measured_count == 9
    assert infl.not_measured_count == 2
    assert infl.missing_count == 1
    assert infl.completeness_ratio == 0.75
    assert infl.coverage_tier == "HIGH"
    assert infl.not_measured_factors == ("CD163", "CD206")
    assert infl.missing_factors == ("NFKBIA",)

    ifn = report.axes["interferon_response_rules"]
    assert ifn.measured_count == 6
    assert ifn.not_measured_count == 1
    assert ifn.missing_count == 5
    assert ifn.completeness_ratio == 0.5
    assert ifn.coverage_tier == "MODERATE"

    low_ax = report.axes["hypoxia_metabolic_stress_rules"]
    assert low_ax.measured_count == 0
    assert low_ax.missing_count == 12
    assert low_ax.completeness_ratio == 0.0
    assert low_ax.coverage_tier == "LOW_COVERAGE"


def test_evaluate_axis_completeness_empty_observations() -> None:
    report = evaluate_axis_completeness({})
    assert report.measured_total == 0
    assert report.not_measured_total == 0
    assert report.missing_total == 96
    assert report.overall_completeness_ratio == 0.0
    for axis in EXPECTED_AXES:
        assert report.axes[axis].coverage_tier == "LOW_COVERAGE"
