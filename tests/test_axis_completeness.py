from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from immune_regulatory_atlas.axis_completeness import (
    EXPECTED_AXES,
    evaluate_axis_completeness,
    load_recommended_96_factors,
)


def _extract_observations_from_case_payload(payload: Any) -> dict[str, Any]:
    known_factors = {
        factor.upper()
        for factors in load_recommended_96_factors().values()
        for factor in factors
    }
    extracted: dict[str, Any] = {}

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            # Case 1: observation-like object with marker/entity name and status/direction
            marker_val = None
            for m_key in ("entity", "marker", "gene", "factor", "symbol", "target"):
                if m_key in node and isinstance(node[m_key], str):
                    candidate = node[m_key].strip().upper()
                    if candidate in known_factors:
                        marker_val = candidate
                        break

            if marker_val is not None:
                status_val: Any = "MEASURED"
                for s_key in ("direction", "status", "state", "level", "value", "measurement"):
                    if s_key in node and node[s_key] is not None:
                        status_val = node[s_key]
                        break
                extracted[marker_val] = status_val

            # Case 2: direct mapping {FACTOR: status/value}
            for k, v in node.items():
                if isinstance(k, str) and k.strip().upper() in known_factors:
                    extracted.setdefault(k.strip().upper(), v)
                _walk(v)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(payload)
    return extracted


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


def test_report_to_dict_and_to_json_roundtrip() -> None:
    report = evaluate_axis_completeness({"IL6": "UP", "TNF": "NOT_MEASURED"})
    as_dict = report.to_dict()
    assert as_dict["total_slots"] == 96
    assert as_dict["measured_total"] == 1
    assert as_dict["not_measured_total"] == 2
    assert as_dict["missing_total"] == 93
    assert set(as_dict["axes"].keys()) == set(EXPECTED_AXES)
    assert isinstance(as_dict["axes"]["inflammation_core_rules"]["measured_factors"], list)

    as_json = report.to_json(indent=2)
    parsed = json.loads(as_json)
    assert parsed == as_dict


def test_evaluate_axis_completeness_on_biological_cases() -> None:
    cases_dir = Path(__file__).resolve().parent / "biological_cases"
    case_files = sorted(
        p for p in cases_dir.glob("case_*.json") if p.is_file()
    )
    assert case_files, f"No biological case JSON files found in {cases_dir}"

    for case_file in case_files:
        payload = json.loads(case_file.read_text(encoding="utf-8-sig"))
        obs = _extract_observations_from_case_payload(payload)
        report = evaluate_axis_completeness(obs)

        assert report.total_slots == 96
        assert (
            report.measured_total + report.not_measured_total + report.missing_total
            == 96
        )
        assert tuple(report.axes.keys()) == EXPECTED_AXES

        for axis_report in report.axes.values():
            assert (
                axis_report.measured_count
                + axis_report.not_measured_count
                + axis_report.missing_count
                == axis_report.total_factors
            )
            assert 0.0 <= axis_report.completeness_ratio <= 1.0
            assert axis_report.coverage_tier in {"HIGH", "MODERATE", "LOW_COVERAGE"}

        # Ensure JSON serialization succeeds cleanly for every case
        serialized = json.loads(report.to_json())
        assert serialized["total_slots"] == 96


def test_evaluate_context_completeness() -> None:
    from immune_regulatory_atlas.inference_modes import (
        InferenceContext,
        evaluate_context_completeness,
    )

    ctx = InferenceContext(
        cell_type="T_cell",
        timepoint="24h",
        oxygen_level="normoxia",
        measurement_levels={"IL6": "UP", "TNF": "NOT_MEASURED"},
    )
    report = evaluate_context_completeness(ctx)
    assert report.total_slots == 96
    assert report.measured_total == 1
    assert report.not_measured_total == 2
    parsed = json.loads(report.to_json())
    assert parsed["total_slots"] == 96



def test_axis_completeness_validation_errors_and_edge_branches(tmp_path) -> None:
    import pytest
    from immune_regulatory_atlas.axis_completeness import _is_explicitly_not_measured

    # Non-dict JSON root -> ValueError (line 32)
    bad_root = tmp_path / "list_root.json"
    bad_root.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON object"):
        load_recommended_96_factors(bad_root)

    # Missing or non-list axis -> ValueError (line 37)
    missing_axis = tmp_path / "missing_axis.json"
    missing_axis.write_text('{"inflammation_core_rules": "not_a_list"}', encoding="utf-8")
    with pytest.raises(ValueError, match="Missing or invalid factor list"):
        load_recommended_96_factors(missing_axis)

    # Wrong factor count != 12 -> ValueError (line 40)
    wrong_count = tmp_path / "wrong_count.json"
    wrong_count.write_text('{"inflammation_core_rules": ["IL6"]}', encoding="utf-8")
    with pytest.raises(ValueError, match="exactly 12 factors"):
        load_recommended_96_factors(wrong_count)

    # Non-None, non-str value in _is_explicitly_not_measured -> False (line 50)
    assert _is_explicitly_not_measured(1.5) is False

    # Duplicate normalized keys & blank key in observations (branch 126->124)
    report = evaluate_axis_completeness({"": "UP", "il6": "UP", "IL6": "DOWN"})
    assert report.axes["inflammation_core_rules"].measured_count == 1
