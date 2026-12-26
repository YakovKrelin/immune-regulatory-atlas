from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping

from immune_regulatory_atlas.cross_axis_evaluator import REQUIRED_CONTEXT_KEYS, is_missing_or_tbd


class CrossAxisOutcome(str, Enum):
    ABSTENTION = "abstention"
    NON_SEPARABLE = "non_separable"
    EDGE_TRIGGERED = "edge_triggered"


class HypothesisDisposition(str, Enum):
    """Contract-level disposition separating data/conflict blocks from flips."""

    BLOCKED_DATA_ERROR = "blocked_data_error"
    BLOCKED_UNRESOLVED_CONFLICT = "blocked_unresolved_conflict"
    CONTEXT_DEPENDENT_FLIP = "context_dependent_flip"
    MECHANISM_CANDIDATE = "mechanism_candidate"


@dataclass(frozen=True)
class CrossAxisContextSpec:
    organism: tuple[str, ...] = ()
    cell_type: str | None = None
    order: str | None = None
    oxygen_level: str | None = None
    sign: str = "unknown"
    on_sign: str = "hard_abstention"


@dataclass(frozen=True)
class CrossAxisEdgeSchema:
    edge_id: str
    source_axis: str = ""
    target_axis: str = ""
    default_sign: str = "unknown"
    default_on_sign: str = "hard_abstention"
    shared_markers: tuple[str, ...] = ()
    confidence_cap: str = "min_axis_confidence"
    context_rules: tuple[CrossAxisContextSpec, ...] = ()


@dataclass(frozen=True)
class CrossAxisEvaluationSchema:
    edge_id: str
    outcome: CrossAxisOutcome
    definitive: bool
    reason: str
    missing_context_keys: tuple[str, ...] = field(default_factory=tuple)
    disposition: HypothesisDisposition | None = None


def parse_cross_axis_edge(raw: Mapping[str, Any]) -> CrossAxisEdgeSchema:
    if not isinstance(raw, Mapping):
        raise ValueError("Cross-axis edge definition must be a mapping.")
    edge_id = str(raw.get("id") or "").strip()
    if not edge_id:
        raise ValueError("Cross-axis edge is missing non-empty 'id'.")

    ctx_specs: list[CrossAxisContextSpec] = []
    for entry in raw.get("sign_by_context") or ():
        if not isinstance(entry, Mapping):
            continue
        org_raw = entry.get("organism")
        if org_raw is None:
            orgs: tuple[str, ...] = ()
        elif isinstance(org_raw, (list, tuple)):
            orgs = tuple(str(x).strip() for x in org_raw if str(x).strip())
        else:
            orgs = (str(org_raw).strip(),) if str(org_raw).strip() else ()

        ctx_specs.append(
            CrossAxisContextSpec(
                organism=orgs,
                cell_type=str(entry["cell_type"]).strip() if entry.get("cell_type") is not None else None,
                order=str(entry["order"]).strip() if entry.get("order") is not None else None,
                oxygen_level=str(entry["oxygen_level"]).strip() if entry.get("oxygen_level") is not None else None,
                sign=str(entry.get("sign") or raw.get("default_sign") or "unknown"),
                on_sign=str(entry.get("on_sign") or raw.get("default_on_sign") or "hard_abstention"),
            )
        )

    policy = raw.get("shared_marker_policy") if isinstance(raw.get("shared_marker_policy"), Mapping) else {}
    markers = tuple(str(m).strip() for m in (raw.get("shared_markers") or ()) if str(m).strip())

    return CrossAxisEdgeSchema(
        edge_id=edge_id,
        source_axis=str(raw.get("source_axis") or ""),
        target_axis=str(raw.get("target_axis") or ""),
        default_sign=str(raw.get("default_sign") or "unknown"),
        default_on_sign=str(raw.get("default_on_sign") or "hard_abstention"),
        shared_markers=markers,
        confidence_cap=str(policy.get("confidence_cap") or "min_axis_confidence"),
        context_rules=tuple(ctx_specs),
    )


def parse_cross_axis_evaluation(
    edge_id: str,
    eval_result: Mapping[str, Any],
    context: Mapping[str, Any] | None = None,
) -> CrossAxisEvaluationSchema:
    norm_edge_id = str(edge_id or "").strip()
    if not norm_edge_id:
        raise ValueError("edge_id must be a non-empty string.")

    outcome_raw = str(eval_result.get("outcome") or "").strip().lower()
    try:
        outcome = CrossAxisOutcome(outcome_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid cross-axis outcome: {outcome_raw!r}") from exc

    definitive = bool(eval_result.get("definitive", False))
    if outcome is not CrossAxisOutcome.EDGE_TRIGGERED and definitive:
        raise ValueError("Only 'edge_triggered' outcomes may set definitive=True.")

    reason = str(eval_result.get("reason") or "").strip()
    if not reason:
        raise ValueError("Cross-axis evaluation requires a non-empty 'reason'.")

    ctx_map = context or {}
    missing = tuple(k for k in REQUIRED_CONTEXT_KEYS if is_missing_or_tbd(ctx_map.get(k)))

    disposition_raw = eval_result.get("disposition")
    disposition: HypothesisDisposition | None = None
    if disposition_raw is not None:
        norm_disp = str(disposition_raw).strip().lower()
        try:
            disposition = HypothesisDisposition(norm_disp)
        except ValueError as exc:
            raise ValueError(f"Invalid hypothesis disposition: {disposition_raw!r}") from exc
    elif missing:
        disposition = HypothesisDisposition.BLOCKED_DATA_ERROR

    return CrossAxisEvaluationSchema(
        edge_id=norm_edge_id,
        outcome=outcome,
        definitive=definitive,
        reason=reason,
        missing_context_keys=missing,
        disposition=disposition,
    )
