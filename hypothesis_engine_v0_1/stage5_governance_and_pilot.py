from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal


class InferenceMode(str, Enum):
    """Allowed inference modes for the core engine."""

    CONDITIONAL_INFERENCE = "conditional_inference"
    PARTIAL_CONDITIONAL_INFERENCE = "partial_conditional_inference"
    WEAK_INFERENCE = "weak_inference"
    HARD_ABSTENTION = "hard_abstention"


class DecisionStatus(str, Enum):
    """Final decision status of the core engine."""

    ACCEPTED = "accepted"
    PROVISIONAL = "provisional"
    ABSTAINED = "abstained"


SeverityLevel = Literal["low", "moderate", "high", "critical"]


@dataclass(frozen=True)
class Limitation:
    """Data or context limitation that may constrain the inference mode."""

    limitation_id: str
    text: str
    affects_mode: bool = False
    blocks_conditional_inference: bool = False
    severity: SeverityLevel = "moderate"

    def __post_init__(self) -> None:
        if not self.limitation_id.strip():
            raise ValueError("limitation_id must be non-empty")
        if not self.text.strip():
            raise ValueError("text must be non-empty")
        if self.blocks_conditional_inference and not self.affects_mode:
            object.__setattr__(self, "affects_mode", True)


@dataclass(frozen=True)
class PilotAnalysis:
    """Isolated container for pilot module outputs.

    Intentionally excluded from core mode and core decision_status.
    """

    pilot_id: str
    pilot_hypotheses: tuple[str, ...] = ()
    pilot_pathways: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CoreEngineOutput:
    """Core engine output with no pilot fields at the root."""

    mode: InferenceMode
    decision_status: DecisionStatus
    core_hypotheses: tuple[str, ...]
    applied_limitations: tuple[Limitation, ...] = ()
    bundle_hash: str | None = None


@dataclass(frozen=True)
class EngineResponse:
    """Top-level response explicitly separating core and pilot_result."""

    core: CoreEngineOutput
    pilot_result: PilotAnalysis | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "mode": self.core.mode.value,
            "decision_status": self.core.decision_status.value,
            "core_hypotheses": list(self.core.core_hypotheses),
            "applied_limitations": [
                {
                    "limitation_id": item.limitation_id,
                    "text": item.text,
                    "affects_mode": item.affects_mode,
                    "blocks_conditional_inference": item.blocks_conditional_inference,
                    "severity": item.severity,
                }
                for item in self.core.applied_limitations
            ],
            "bundle_hash": self.core.bundle_hash,
            "pilot_result": None,
        }
        if self.pilot_result is not None:
            payload["pilot_result"] = {
                "pilot_id": self.pilot_result.pilot_id,
                "pilot_hypotheses": list(self.pilot_result.pilot_hypotheses),
                "pilot_pathways": list(self.pilot_result.pilot_pathways),
                "notes": list(self.pilot_result.notes),
                "metadata": dict(self.pilot_result.metadata),
            }
        return payload


def resolve_inference_mode(
    *,
    has_direct_conflict: bool,
    has_timepoint: bool,
    has_oxygen_level: bool,
    has_complete_conditions: bool = True,
    limitations: tuple[Limitation, ...] | list[Limitation] = (),
) -> InferenceMode:
    """Resolve core inference mode from conflicts, context completeness, and limitations."""
    limitation_tuple = tuple(limitations)

    if has_direct_conflict:
        return InferenceMode.HARD_ABSTENTION

    if not has_timepoint or not has_oxygen_level:
        return InferenceMode.WEAK_INFERENCE

    blocks_conditional = any(
        item.blocks_conditional_inference for item in limitation_tuple
    )

    if blocks_conditional:
        if has_complete_conditions:
            return InferenceMode.PARTIAL_CONDITIONAL_INFERENCE
        return InferenceMode.WEAK_INFERENCE

    if not has_complete_conditions:
        return InferenceMode.PARTIAL_CONDITIONAL_INFERENCE

    return InferenceMode.CONDITIONAL_INFERENCE


def _derive_decision_status(mode: InferenceMode) -> DecisionStatus:
    if mode == InferenceMode.HARD_ABSTENTION:
        return DecisionStatus.ABSTAINED
    if mode == InferenceMode.CONDITIONAL_INFERENCE:
        return DecisionStatus.ACCEPTED
    return DecisionStatus.PROVISIONAL


def build_pilot_analysis_from_sources(
    *,
    pilot_id: str,
    il1_hypoxia_output: dict[str, Any] | None = None,
    bifurcation_output: dict[str, Any] | None = None,
    context_bridge_output: dict[str, Any] | None = None,
) -> PilotAnalysis | None:
    """Build an isolated PilotAnalysis from pilot sources without mutating core."""
    sources = [
        ("il1_hypoxia_pilot", il1_hypoxia_output),
        ("bifurcation_pilot", bifurcation_output),
        ("pilot_context_bridge", context_bridge_output),
    ]
    active_sources = [(name, data) for name, data in sources if data]
    if not active_sources:
        return None

    hypotheses: list[str] = []
    pathways: list[str] = []
    notes: list[str] = []
    metadata: dict[str, Any] = {
        "isolated_from_core_decision": True,
        "sources": [name for name, _ in active_sources],
    }

    for source_name, data in active_sources:
        assert data is not None
        for hyp in data.get("hypotheses", ()):
            if hyp not in hypotheses:
                hypotheses.append(hyp)
        for pwy in data.get("pathways", ()):
            if pwy not in pathways:
                pathways.append(pwy)
        for note in data.get("notes", ()):
            notes.append(f"[{source_name}] {note}")
        if "context_summary" in data:
            metadata[f"{source_name}_context"] = data["context_summary"]

    return PilotAnalysis(
        pilot_id=pilot_id,
        pilot_hypotheses=tuple(hypotheses),
        pilot_pathways=tuple(pathways),
        notes=tuple(notes),
        metadata=metadata,
    )


def run_isolated_core_evaluation(
    *,
    core_hypotheses: list[str] | tuple[str, ...],
    has_direct_conflict: bool = False,
    has_timepoint: bool = True,
    has_oxygen_level: bool = True,
    has_complete_conditions: bool = True,
    limitations: list[Limitation] | tuple[Limitation, ...] = (),
    bundle_hash: str | None = None,
    pilot_analysis: PilotAnalysis | None = None,
) -> EngineResponse:
    """Evaluate core state and attach PilotAnalysis solely under pilot_result."""
    limitation_tuple = tuple(limitations)
    mode = resolve_inference_mode(
        has_direct_conflict=has_direct_conflict,
        has_timepoint=has_timepoint,
        has_oxygen_level=has_oxygen_level,
        has_complete_conditions=has_complete_conditions,
        limitations=limitation_tuple,
    )
    decision_status = _derive_decision_status(mode)

    core = CoreEngineOutput(
        mode=mode,
        decision_status=decision_status,
        core_hypotheses=tuple(core_hypotheses),
        applied_limitations=limitation_tuple,
        bundle_hash=bundle_hash,
    )
    return EngineResponse(core=core, pilot_result=pilot_analysis)

def _dedupe_preserve_order(items):
    seen = set()
    ordered = []
    for item in items:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return tuple(ordered)


def filter_pilot_analysis(
    pilot,
    *,
    include_sources=None,
    exclude_sources=None,
    hypothesis_prefixes=None,
    pathway_prefixes=None,
):
    """Return a filtered copy of PilotAnalysis without mutating input or core."""
    inc = set(include_sources) if include_sources is not None else None
    exc = set(exclude_sources) if exclude_sources is not None else set()
    h_pre = tuple(hypothesis_prefixes) if hypothesis_prefixes is not None else None
    p_pre = tuple(pathway_prefixes) if pathway_prefixes is not None else None

    raw_src = pilot.metadata.get("sources")
    src_list = list(raw_src) if isinstance(raw_src, (list, tuple)) else []

    def _source_allowed(src):
        if inc is not None and src not in inc:
            return False
        if src in exc:
            return False
        return True

    filtered_sources = [s for s in src_list if _source_allowed(s)] if src_list else []
    filtered_hyps = tuple(
        h for h in pilot.pilot_hypotheses if h_pre is None or h.startswith(h_pre)
    )
    filtered_pwys = tuple(
        p for p in pilot.pilot_pathways if p_pre is None or p.startswith(p_pre)
    )

    filtered_notes = []
    for note in pilot.notes:
        if note.startswith("[") and "]" in note:
            tag = note[1 : note.index("]")]
            if src_list and not _source_allowed(tag):
                continue
        filtered_notes.append(note)

    next_meta = dict(pilot.metadata)
    next_meta["isolated_from_core_decision"] = True
    if "sources" in next_meta:
        next_meta["sources"] = filtered_sources
    for key in list(next_meta.keys()):
        if key.endswith("_context") and not _source_allowed(key[: -len("_context")]):
            del next_meta[key]

    return PilotAnalysis(
        pilot_id=pilot.pilot_id,
        pilot_hypotheses=filtered_hyps,
        pilot_pathways=filtered_pwys,
        notes=tuple(filtered_notes),
        metadata=next_meta,
    )


def merge_pilot_analyses(pilot_id, pilots):
    """Aggregate multiple PilotAnalysis instances into one isolated PilotAnalysis."""
    items = list(pilots)
    if not items:
        return None

    hyps = []
    pwys = []
    notes = []
    sources = []
    merged_meta = {"isolated_from_core_decision": True}

    for p in items:
        hyps.extend(p.pilot_hypotheses)
        pwys.extend(p.pilot_pathways)
        notes.extend(p.notes)
        raw_src = p.metadata.get("sources")
        if isinstance(raw_src, (list, tuple)):
            for s in raw_src:
                if s not in sources:
                    sources.append(s)
        for k, v in p.metadata.items():
            if k not in {"isolated_from_core_decision", "sources"}:
                merged_meta[k] = v

    if sources:
        merged_meta["sources"] = sources

    return PilotAnalysis(
        pilot_id=pilot_id,
        pilot_hypotheses=_dedupe_preserve_order(hyps),
        pilot_pathways=_dedupe_preserve_order(pwys),
        notes=_dedupe_preserve_order(notes),
        metadata=merged_meta,
    )



def _filter_by_prefixes(values, prefixes):
    if prefixes is None:
        return tuple(values)
    return tuple(v for v in values if any(str(v).startswith(p) for p in prefixes))


def finalize_filtered_pilot_analysis(
    pilot: PilotAnalysis,
    *,
    include_sources=None,
    exclude_sources=None,
    hypothesis_prefixes=None,
    pathway_prefixes=None,
) -> PilotAnalysis:
    """Return a non-mutating filtered PilotAnalysis preserving core isolation."""
    inc = set(include_sources) if include_sources is not None else None
    exc = set(exclude_sources) if exclude_sources is not None else set()
    h_pre = tuple(hypothesis_prefixes) if hypothesis_prefixes is not None else None
    p_pre = tuple(pathway_prefixes) if pathway_prefixes is not None else None

    filtered_hyp = _dedupe_preserve_order(_filter_by_prefixes(pilot.pilot_hypotheses, h_pre))
    filtered_path = _dedupe_preserve_order(_filter_by_prefixes(pilot.pilot_pathways, p_pre))

    meta_copy = dict(pilot.metadata)
    raw_src = meta_copy.get("sources")
    if isinstance(raw_src, (list, tuple)):
        meta_copy["sources"] = [
            s
            for s in raw_src
            if (inc is None or s in inc) and (s not in exc)
        ]

    return PilotAnalysis(
        pilot_id=pilot.pilot_id,
        pilot_hypotheses=filtered_hyp,
        pilot_pathways=filtered_path,
        notes=tuple(pilot.notes),
        metadata=meta_copy,
    )


def aggregate_pilot_analyses(
    pilot_id: str,
    analyses: list[PilotAnalysis] | tuple[PilotAnalysis, ...],
) -> PilotAnalysis | None:
    """Aggregate multiple isolated PilotAnalysis instances without mutating inputs."""
    valid = [a for a in analyses if a is not None]
    if not valid:
        return None

    hypotheses: list[str] = []
    pathways: list[str] = []
    notes: list[str] = []
    sources: list[str] = []
    source_ids: list[str] = []

    for item in valid:
        hypotheses.extend(item.pilot_hypotheses)
        pathways.extend(item.pilot_pathways)
        notes.extend(item.notes)
        source_ids.append(item.pilot_id)
        raw_src = item.metadata.get("sources") if isinstance(item.metadata, dict) else None
        if isinstance(raw_src, (list, tuple)):
            sources.extend(str(s) for s in raw_src)

    agg_meta: dict[str, object] = {
        "aggregated_pilot_ids": list(_dedupe_preserve_order(source_ids)),
        "pilot_count": len(valid),
    }
    if sources:
        agg_meta["sources"] = list(_dedupe_preserve_order(sources))

    return PilotAnalysis(
        pilot_id=pilot_id,
        pilot_hypotheses=_dedupe_preserve_order(hypotheses),
        pilot_pathways=_dedupe_preserve_order(pathways),
        notes=_dedupe_preserve_order(notes),
        metadata=agg_meta,
    )
