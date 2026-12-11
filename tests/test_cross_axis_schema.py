from __future__ import annotations

import pytest

from immune_regulatory_atlas.cross_axis_evaluator import evaluate_case_with_yaml
from immune_regulatory_atlas.cross_axis_schema import (
    CrossAxisEvaluationSchema,
    CrossAxisOutcome,
    parse_cross_axis_edge,
    parse_cross_axis_evaluation,
)


def test_parse_cross_axis_edge_and_evaluation():
    raw_edge = {
        "id": "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER",
        "source_axis": "hypoxia_metabolic_stress_rules",
        "target_axis": "inflammation_core_rules",
        "default_sign": "positive",
        "default_on_sign": "conditional_inference",
        "shared_markers": ["IL6"],
        "shared_marker_policy": {"confidence_cap": "min_axis_confidence"},
        "sign_by_context": [
            {
                "organism": ["Homo sapiens", "Mus musculus"],
                "cell_type": "macrophage",
                "order": "hypoxia_then_LPS",
                "oxygen_level": "1%",
                "sign": "positive",
                "on_sign": "conditional_inference",
            }
        ],
    }

    parsed_edge = parse_cross_axis_edge(raw_edge)
    assert parsed_edge.edge_id == "EDGE_HYPOXIA__INFLAMMATION__IL6_ORDER"
    assert parsed_edge.shared_markers == ("IL6",)
    assert len(parsed_edge.context_rules) == 1
    assert parsed_edge.context_rules[0].organism == ("Homo sapiens", "Mus musculus")

    case = {
        "edge_id": parsed_edge.edge_id,
        "context": {
            "organism": "Homo sapiens",
            "cell_type": "macrophage",
            "order": "hypoxia_then_LPS",
            "oxygen_level": "1%",
            "timepoint": "6h",
        },
        "axis_modes": {
            "hypoxia_metabolic_stress_rules": "CONDITIONAL_INFERENCE",
            "inflammation_core_rules": "CONDITIONAL_INFERENCE",
        },
        "observations": [{"entity": "IL6", "assay": "protein"}],
    }
    raw_eval = evaluate_case_with_yaml(case, [raw_edge])
    parsed_eval = parse_cross_axis_evaluation(parsed_edge.edge_id, raw_eval, case["context"])

    assert isinstance(parsed_eval, CrossAxisEvaluationSchema)
    assert parsed_eval.outcome is CrossAxisOutcome.EDGE_TRIGGERED
    assert parsed_eval.definitive is True
    assert parsed_eval.missing_context_keys == ()


def test_parse_cross_axis_evaluation_rejects_invalid_definitive_non_triggered():
    with pytest.raises(ValueError, match="definitive=True"):
        parse_cross_axis_evaluation(
            "EDGE_X",
            {"outcome": "abstention", "definitive": True, "reason": "bad_flag"},
        )


def test_cross_axis_schema_error_and_scalar_organism_branches() -> None:
    with pytest.raises(ValueError, match="mapping"):
        parse_cross_axis_edge(["not-a-mapping"])  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="missing non-empty 'id'"):
        parse_cross_axis_edge({"id": "  "})

    edge = parse_cross_axis_edge(
        {
            "id": "EDGE_SCALAR_ORG",
            "sign_by_context": [
                "invalid_entry",
                {"organism": "Mus musculus", "oxygen_level": "1%"},
            ],
        }
    )
    assert len(edge.context_rules) == 1
    assert edge.context_rules[0].organism == ("Mus musculus",)
    assert edge.context_rules[0].oxygen_level == "1%"
    empty_org_edge = parse_cross_axis_edge(
        {"id": "EDGE_EMPTY_ORG", "sign_by_context": [{"organism": "   "}]}
    )
    assert empty_org_edge.context_rules[0].organism == ()

    with pytest.raises(ValueError, match="edge_id must be a non-empty string"):
        parse_cross_axis_evaluation("", {"outcome": "abstention", "definitive": False, "reason": "x"})

    with pytest.raises(ValueError, match="Invalid cross-axis outcome"):
        parse_cross_axis_evaluation("EDGE_X", {"outcome": "bogus", "definitive": False, "reason": "x"})

    with pytest.raises(ValueError, match="non-empty 'reason'"):
        parse_cross_axis_evaluation("EDGE_X", {"outcome": "abstention", "definitive": False, "reason": "  "})


def test_cross_axis_schema_context_fields_and_empty_context() -> None:
    edge = parse_cross_axis_edge(
        {
            "id": "EDGE_CTX_FIELDS",
            "sign_by_context": [
                {
                    "cell_type": "macrophage",
                    "order": "hypoxia_then_LPS",
                    "oxygen_level": "1%",
                }
            ],
        }
    )
    assert edge.context_rules[0].cell_type == "macrophage"
    assert edge.context_rules[0].order == "hypoxia_then_LPS"

    parsed_no_ctx = parse_cross_axis_evaluation(
        "EDGE_CTX_FIELDS",
        {"outcome": "abstention", "definitive": False, "reason": "missing_or_tbd_context"},
    )
    assert len(parsed_no_ctx.missing_context_keys) == 5
