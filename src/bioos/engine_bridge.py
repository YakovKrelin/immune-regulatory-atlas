from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import bioos.results_export as results_export_mod
from bioos.results_export import ExportConfig, ExportResult, export_workflow_result
from bioos.target_pathway_workflow import (
    TargetPathwayWorkflowResult,
    prioritize_and_aggregate_targets,
)


def _as_dict(obj: Any) -> dict[str, Any]:
    if obj is None:
        return {}
    if isinstance(obj, Mapping):
        return dict(obj)
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "__dict__"):
        return dict(vars(obj))
    return {}


def _coerce_for_export_workflow_result(workflow_result: TargetPathwayWorkflowResult) -> Any:
    """Ensure workflow_result matches the TargetPathwayWorkflowResult class identity in results_export."""
    expected_cls = getattr(results_export_mod, "TargetPathwayWorkflowResult", None)
    if expected_cls is None or isinstance(workflow_result, expected_cls):
        return workflow_result

    fields = getattr(expected_cls, "model_fields", None) or {}
    kwargs: dict[str, Any] = {}
    for field_name in fields:
        if hasattr(workflow_result, field_name):
            kwargs[field_name] = getattr(workflow_result, field_name)
    if kwargs:
        return expected_cls(**kwargs)

    return expected_cls(
        targets=getattr(workflow_result, "targets", []),
        pathways=getattr(workflow_result, "pathways", []),
        summary=getattr(workflow_result, "summary", None),
    )


def adapt_engine_outputs_to_workflow_records(
    engine_output: Any,
    scoring_traces_by_target: Mapping[str, Any] | None = None,
    default_group: str = "unassigned",
) -> list[dict[str, Any]]:
    """Map HypothesisEngineOutput.hypotheses and per-target ScoringTrace objects to flat records."""
    traces = dict(scoring_traces_by_target or {})
    raw_hyps = getattr(engine_output, "hypotheses", None) or {}

    if isinstance(raw_hyps, Mapping):
        items = list(raw_hyps.items())
    else:
        items = [(getattr(h, "hypothesis_id", f"hyp_{i}"), h) for i, h in enumerate(raw_hyps)]

    records: list[dict[str, Any]] = []
    for hyp_key, hyp_val in items:
        h_dict = _as_dict(hyp_val)
        target_id = str(
            h_dict.get("target_id")
            or h_dict.get("target")
            or h_dict.get("entity")
            or hyp_key
        )
        trace_dict = _as_dict(traces.get(target_id) or traces.get(str(hyp_key)))

        net_score = float(
            trace_dict["net_score"]
            if trace_dict.get("net_score") is not None
            else (h_dict.get("score") or h_dict.get("confidence") or 0.0)
        )
        conflict_penalty = float(
            trace_dict["conflict_penalty"]
            if trace_dict.get("conflict_penalty") is not None
            else (
                1.0
                if (h_dict.get("rule_conflict") or h_dict.get("evidence_conflict"))
                else 0.0
            )
        )
        decision_status = str(
            h_dict.get("decision_status")
            or h_dict.get("evidence_status")
            or getattr(engine_output, "mode", "UNKNOWN")
        )
        pathway_group = str(
            h_dict.get("pathway")
            or h_dict.get("module")
            or h_dict.get("group")
            or default_group
        )

        records.append(
            {
                "target_id": target_id,
                "group": pathway_group,
                "metrics": {
                    "net_score": net_score,
                    "conflict_penalty": conflict_penalty,
                },
                "decision_status": decision_status,
            }
        )

    return records


def run_engine_to_bioos_export(
    engine_output: Any,
    weights: Mapping[str, float | int],
    group_mapping: Mapping[str, str],
    export_config: ExportConfig,
    scoring_traces_by_target: Mapping[str, Any] | None = None,
    default_group: str = "unassigned",
) -> tuple[TargetPathwayWorkflowResult, ExportResult]:
    """Run BioOS target prioritization/pathway aggregation and export results."""
    records = adapt_engine_outputs_to_workflow_records(
        engine_output=engine_output,
        scoring_traces_by_target=scoring_traces_by_target,
        default_group=default_group,
    )
    workflow_result = prioritize_and_aggregate_targets(
        records=records,
        weights=dict(weights),
        group_mapping=dict(group_mapping),
        default_group=default_group,
    )
    exportable_workflow = _coerce_for_export_workflow_result(workflow_result)
    export_result = export_workflow_result(exportable_workflow, config=export_config)
    return workflow_result, export_result
