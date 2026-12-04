from __future__ import annotations

import pytest

try:
    import yaml
except ModuleNotFoundError:
    yaml = None

SAMPLE_EDGE_YAML = """
schema_version: 1
cross_axis_edges:
  - id: EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER
    axes:
      source: hypoxia_metabolic_stress_rules
      target: inflammation_core_rules
    review_status: draft
    effect_on: IL6_output
    effect_sign: context_dependent
    default_sign: unknown
    default_on_sign: hard_abstention
    temporal_order_matters: true
    sign_by_context:
      - organism:
          - human
          - mouse
        cell_type: macrophage
        order: hypoxia_then_LPS
        oxygen_level: null
        oxygen_level_note: TBD_from_source
        sign: suppress
        on_sign: downgrade_to_weak
      - organism:
          - human
          - mouse
        cell_type: macrophage
        order: LPS_then_hypoxia
        sign: unknown
        on_sign: hard_abstention
    required_context:
      - organism
      - cell_type
      - order
      - oxygen_level
      - timepoint
    required_measurements:
      - M_IL6_SECRETED
      - M_HIF_ACTIVITY
      - M_NFKB_ACTIVITY
    shared_markers:
      - IL6
    shared_marker_policy:
      mode: single_count_non_separable
      confidence_cap: min_axis_confidence
    manipulation_checks:
      - measurement_id: M_HIF1A_PROTEIN
        condition:
          oxygen_level: null
          condition_note: TBD
    discriminating_perturbations:
      - P_HIF_KD_THEN_IL6
      - P_NFKB_INHIBIT_THEN_IL6
    negative_control:
      - C_NORMOXIA_NO_LPS
    evidence:
      source: null
"""


def validate_edge_spec(edge: dict) -> list[str]:
    errors: list[str] = []
    status = edge.get("review_status")
    source = (edge.get("evidence") or {}).get("source")
    if status != "draft" and not source:
        errors.append(f"Edge {edge.get('id')} has review_status={status!r} without evidence.source")
    if edge.get("default_sign") != "unknown":
        errors.append("default_sign must be 'unknown'")
    if edge.get("default_on_sign") != "hard_abstention":
        errors.append("default_on_sign must be 'hard_abstention'")
    policy = edge.get("shared_marker_policy") or {}
    if policy.get("confidence_cap") != "min_axis_confidence":
        errors.append("shared_marker_policy.confidence_cap must be 'min_axis_confidence'")
    return errors


def resolve_sign_action(edge: dict, order: str | None, oxygen_level: object) -> str:
    if oxygen_level is None or (isinstance(oxygen_level, str) and oxygen_level.strip().upper().startswith("TBD")):
        return edge.get("default_on_sign", "hard_abstention")
    for entry in edge.get("sign_by_context") or []:
        if entry.get("order") == order:
            sign = entry.get("sign", edge.get("default_sign", "unknown"))
            if sign == "unknown":
                return "hard_abstention"
            return str(entry.get("on_sign") or "downgrade_to_weak")
    return str(edge.get("default_on_sign") or "hard_abstention")


def test_edge_yaml_parses_and_enforces_guardrails() -> None:
    if yaml is None:
        pytest.skip("PyYAML not installed in environment")
    doc = yaml.safe_load(SAMPLE_EDGE_YAML)
    assert doc["schema_version"] == 1
    edge = doc["cross_axis_edges"][0]
    assert validate_edge_spec(edge) == []


def test_unknown_order_and_tbd_oxygen_trigger_abstention() -> None:
    if yaml is None:
        pytest.skip("PyYAML not installed in environment")
    edge = yaml.safe_load(SAMPLE_EDGE_YAML)["cross_axis_edges"][0]
    assert resolve_sign_action(edge, "hypoxia_then_LPS", "TBD_from_source") == "hard_abstention"
    assert resolve_sign_action(edge, "LPS_then_hypoxia", "1%") == "hard_abstention"
    assert resolve_sign_action(edge, "hypoxia_then_LPS", "1%") == "downgrade_to_weak"


def test_non_draft_without_source_is_rejected() -> None:
    bad_edge = {
        "id": "EDGE_TEST",
        "review_status": "active",
        "default_sign": "unknown",
        "default_on_sign": "hard_abstention",
        "shared_marker_policy": {"confidence_cap": "min_axis_confidence"},
        "evidence": {"source": None},
    }
    errors = validate_edge_spec(bad_edge)
    assert any("without evidence.source" in e for e in errors)
