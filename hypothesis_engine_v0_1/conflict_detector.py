from __future__ import annotations

from collections.abc import Mapping
from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field

from hypothesis_engine_v0_1.biological_layers import (
    resolve_biological_entity,
    validate_measurement_compatibility,
)
from hypothesis_engine_v0_1.schemas import (
    BiologicalContext,
    DataType,
    EvidenceRecord,
    MeasurementLevel,
    ModelPriorKnowledgeNote,
    Observation,
    SignalDirection,
    TargetSpec,
    parse_oxygen_percent,
)


class NegativeEvidenceStatus(str, Enum):
    NO_EFFECT_OBSERVED = "no_effect_observed"
    NOT_REPLICATED = "not_replicated"
    REFUTED = "refuted"
    RETRACTED = "retracted"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class DetectedConflict(BaseModel):
    conflict_type: Literal[
        "context_conflict",
        "evidence_conflict",
        "measurement_level_conflict",
        "direction_conflict",
        "species_conflict",
        "cell_type_conflict",
        "timepoint_conflict",
        "rule_conflict",
    ]
    severity: Literal["low", "medium", "high"] = "medium"
    auto_resolved: Literal[False] = False
    involved_ids: list[str] = Field(default_factory=list)
    description: str


class ProvenanceRecord(BaseModel):
    claim: str
    source_type: Literal["user_observation", "evidence_record", "model_prior_knowledge"]
    source_id: str
    generated_by: str
    citable_as_evidence: bool
    requires_curator_review: bool = False
    negative_evidence_status: NegativeEvidenceStatus | None = None


class ConflictAndProvenanceReport(BaseModel):
    conflicts: list[DetectedConflict] = Field(default_factory=list)
    negative_evidence_items: list[ProvenanceRecord] = Field(default_factory=list)
    provenance_records: list[ProvenanceRecord] = Field(default_factory=list)


def _negative_tokens_from_bundle(rules_bundle: object | None) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    neg_cfg = getattr(rules_bundle, "negative_evidence_tokens", None) if rules_bundle is not None else None
    retracted = tuple(getattr(neg_cfg, "retracted", None) or ("retract",))
    no_effect = tuple(getattr(neg_cfg, "no_effect", None) or ("no effect", "null effect"))
    not_replicated = tuple(getattr(neg_cfg, "not_replicated", None) or ("not replicated", "failed to replicate"))
    refuted = tuple(getattr(neg_cfg, "refuted", None) or ("refut", "contradict"))
    return retracted, no_effect, not_replicated, refuted


def classify_negative_evidence(
    evidence: EvidenceRecord,
    *,
    replicated: bool | None = None,
    effect_observed: bool | None = None,
    rules_bundle: object | None = None,
) -> NegativeEvidenceStatus:
    retracted_toks, no_effect_toks, not_rep_toks, refuted_toks = _negative_tokens_from_bundle(rules_bundle)
    text = f"{evidence.claim_summary} {evidence.evidence_type} {evidence.assertion_method}".lower()
    if any(tok in text for tok in retracted_toks):
        return NegativeEvidenceStatus.RETRACTED
    if effect_observed is False or any(tok in text for tok in no_effect_toks):
        return NegativeEvidenceStatus.NO_EFFECT_OBSERVED
    if replicated is False or any(tok in text for tok in not_rep_toks):
        return NegativeEvidenceStatus.NOT_REPLICATED
    if any(tok in text for tok in refuted_toks) or bool(evidence.contradicts_hypothesis_ids):
        return NegativeEvidenceStatus.REFUTED
    return NegativeEvidenceStatus.INSUFFICIENT_EVIDENCE


def detect_conflicts(
    *,
    context: BiologicalContext,
    target: TargetSpec,
    observations: list[Observation],
    evidence_records: list[EvidenceRecord] | None = None,
    data_type: DataType | None = None,
    cell_composition_changed: bool | None = None,
    rules_bundle: object | None = None,
) -> list[DetectedConflict]:
    conflicts: list[DetectedConflict] = []
    ev_list = evidence_records or []

    by_entity: dict[str, list[Observation]] = {}
    for obs in observations:
        resolved = resolve_biological_entity(obs.entity)
        by_entity.setdefault(resolved.canonical_id, []).append(obs)

        compat = validate_measurement_compatibility(target.level, obs.level)
        if not compat.is_compatible and compat.status != "unspecified_level":
            conflicts.append(
                DetectedConflict(
                    conflict_type="measurement_level_conflict",
                    severity="high",
                    involved_ids=[obs.observation_id],
                    description=f"{obs.observation_id} ({resolved.canonical_id}): {compat.reason}",
                )
            )

    for canonical_id, group in by_entity.items():
        if len(group) < 2:
            continue
        directions = {obs.resolve_direction() for obs in group if obs.resolve_direction() != SignalDirection.NOT_MEASURED}
        if SignalDirection.UP in directions and SignalDirection.DOWN in directions:
            conflicts.append(
                DetectedConflict(
                    conflict_type="direction_conflict",
                    severity="high",
                    involved_ids=[o.observation_id for o in group],
                    description=(
                        f"Conflicting UP and DOWN directions for canonical entity {canonical_id} "
                        f"across {[o.observation_id for o in group]}."
                    ),
                )
            )

        levels = {obs.level for obs in group if obs.level != MeasurementLevel.NOT_SPECIFIED}
        if len(levels) > 1:
            conflicts.append(
                DetectedConflict(
                    conflict_type="measurement_level_conflict",
                    severity="medium",
                    involved_ids=[o.observation_id for o in group],
                    description=(
                        f"Multiple measurement levels ({sorted(l.value for l in levels)}) "
                        f"observed for {canonical_id} without harmonization."
                    ),
                )
            )

        timepoints = {(obs.timepoint or "").strip() for obs in group if (obs.timepoint or "").strip()}
        if len(timepoints) > 1:
            conflicts.append(
                DetectedConflict(
                    conflict_type="timepoint_conflict",
                    severity="low",
                    involved_ids=[o.observation_id for o in group],
                    description=(
                        f"Observations for {canonical_id} span multiple timepoints "
                        f"({sorted(timepoints)}) without longitudinal alignment."
                    ),
                )
            )

    ox_cfg = getattr(rules_bundle, "oxygen_thresholds", None) if rules_bundle is not None else None
    low_pct_max = float(getattr(ox_cfg, "detector_low_pct_max", 5.0))
    low_cond_tok = str(getattr(ox_cfg, "detector_low_condition_token", "normox")).lower()
    high_pct_min = float(getattr(ox_cfg, "detector_high_pct_min", 18.0))
    high_cond_tok = str(getattr(ox_cfg, "detector_high_condition_token", "hypox")).lower()

    ox_pct = parse_oxygen_percent(context.condition.oxygen_level or context.condition.oxygen)
    cond_text = " ".join(
        part.strip().lower()
        for part in (context.condition.oxygen, context.condition.oxygen_level, context.condition.stimulus)
        if part and part.strip()
    )
    if (ox_pct is not None and ox_pct < low_pct_max and low_cond_tok in cond_text) or (
        ox_pct is not None and ox_pct >= high_pct_min and high_cond_tok in cond_text
    ):
        conflicts.append(
            DetectedConflict(
                conflict_type="context_conflict",
                severity="high",
                involved_ids=[context.organism or "unknown_organism"],
                description=(
                    f"Oxygen percentage ({ox_pct}%) contradicts condition text "
                    f"({context.condition.oxygen_level or context.condition.oxygen})."
                ),
            )
        )

    if data_type in {DataType.BULK_RNA_SEQ, DataType.BULK_TISSUE_RNA_SEQ} and cell_composition_changed is True:
        conflicts.append(
            DetectedConflict(
                conflict_type="rule_conflict",
                severity="high",
                involved_ids=[o.observation_id for o in observations],
                description=(
                    "Bulk expression shift coincides with changed cell composition; "
                    "cannot attribute solely to per-cell transcriptional activation."
                ),
            )
        )

    for ev in ev_list:
        overlap = set(ev.supports_hypothesis_ids) & set(ev.contradicts_hypothesis_ids)
        if overlap:
            conflicts.append(
                DetectedConflict(
                    conflict_type="evidence_conflict",
                    severity="medium",
                    involved_ids=[ev.evidence_id],
                    description=(
                        f"EvidenceRecord {ev.evidence_id} lists conflicting support and "
                        f"contradiction for hypotheses: {sorted(overlap)}."
                    ),
                )
            )

    return conflicts


def _extract_program_direction(program_entry: object) -> str | None:
    if program_entry is None:
        return None
    if isinstance(program_entry, str):
        return program_entry.strip().upper() or None
    if isinstance(program_entry, dict):
        raw_dir = program_entry.get("direction") or program_entry.get("state") or program_entry.get("status")
    else:
        raw_dir = (
            getattr(program_entry, "direction", None)
            or getattr(program_entry, "state", None)
            or getattr(program_entry, "status", None)
        )
    if raw_dir is None:
        return None
    val = getattr(raw_dir, "value", raw_dir)
    return str(val).strip().upper() or None


def _matches_side(side_cfg: object, *, program_statuses: dict[str, object], active_hypotheses: set[str]) -> str | None:
    if not isinstance(side_cfg, Mapping):
        return None
    prog = side_cfg.get("program")
    if isinstance(prog, str) and prog:
        expected_state = str(side_cfg.get("state", "")).strip().upper()
        actual_state = _extract_program_direction(program_statuses.get(prog))
        if expected_state and actual_state == expected_state:
            return prog
        return None
    hyp = side_cfg.get("hypothesis")
    if isinstance(hyp, str) and hyp:
        expected_active = side_cfg.get("active", True)
        is_active = hyp in active_hypotheses
        if bool(is_active) == bool(expected_active):
            return hyp
    return None


def evaluate_rule_conflicts(
    rules_bundle: object | None,
    *,
    observations: list[Observation] | None = None,
    program_statuses: dict[str, object] | None = None,
    active_hypotheses: set[str] | list[str] | tuple[str, ...] | None = None,
) -> list[DetectedConflict]:
    """Оценивает декларативные правила конфликтов (C001-C003) из бандла правил."""
    if rules_bundle is None:
        return []
    conflicts_map = getattr(rules_bundle, "conflicts", None)
    if not conflicts_map:
        return []

    prog_map = program_statuses or {}
    hyp_set = set(active_hypotheses or ())
    obs_list = observations or []
    results: list[DetectedConflict] = []

    for conflict_id, spec in conflicts_map.items():
        kind = getattr(spec, "kind", "")
        raw = getattr(spec, "raw", {}) or {}
        rationale = getattr(spec, "rationale", "") or f"Conflict rule {conflict_id} triggered."
        blocks_cond = bool(getattr(spec, "blocks_conditional_inference", False))
        severity: Literal["low", "medium", "high"] = "high" if blocks_cond else "medium"

        if kind == "direct_program_conflict":
            left_match = _matches_side(raw.get("left"), program_statuses=prog_map, active_hypotheses=hyp_set)
            right_match = _matches_side(raw.get("right"), program_statuses=prog_map, active_hypotheses=hyp_set)
            if left_match and right_match:
                results.append(
                    DetectedConflict(
                        conflict_type="rule_conflict",
                        severity=severity,
                        involved_ids=[left_match, right_match],
                        description=f"[{conflict_id}] {rationale}",
                    )
                )
        elif kind == "hypothesis_opposition":
            left_match = _matches_side(raw.get("left"), program_statuses=prog_map, active_hypotheses=hyp_set)
            right_match = _matches_side(raw.get("right"), program_statuses=prog_map, active_hypotheses=hyp_set)
            if left_match and right_match:
                results.append(
                    DetectedConflict(
                        conflict_type="rule_conflict",
                        severity=severity,
                        involved_ids=[left_match, right_match],
                        description=f"[{conflict_id}] {rationale}",
                    )
                )
        elif kind == "partial_marker_conflict":
            if bool(raw.get("within_program")) and bool(raw.get("on_mixed_directions")):
                by_entity_dirs: dict[str, set[str]] = {}
                by_entity_obs: dict[str, list[str]] = {}
                for obs in obs_list:
                    direction = obs.resolve_direction()
                    if direction not in {SignalDirection.UP, SignalDirection.DOWN}:
                        continue
                    key = resolve_biological_entity(obs.entity).canonical_id
                    by_entity_dirs.setdefault(key, set()).add(direction.value.upper())
                    by_entity_obs.setdefault(key, []).append(obs.observation_id)
                matched_any = False
                for entity_key, dirs in by_entity_dirs.items():
                    if "UP" in dirs and "DOWN" in dirs:
                        matched_any = True
                        results.append(
                            DetectedConflict(
                                conflict_type="rule_conflict",
                                severity=severity,
                                involved_ids=by_entity_obs[entity_key],
                                description=f"[{conflict_id}] ({entity_key}): {rationale}",
                            )
                        )
                if not matched_any:
                    all_dirs = {d for dirs in by_entity_dirs.values() for d in dirs}
                    if "UP" in all_dirs and "DOWN" in all_dirs:
                        all_obs_ids = [oid for oids in by_entity_obs.values() for oid in oids]
                        results.append(
                            DetectedConflict(
                                conflict_type="rule_conflict",
                                severity=severity,
                                involved_ids=all_obs_ids,
                                description=f"[{conflict_id}]: {rationale}",
                            )
                        )

    return results


def resolve_rule_conflict_target_mode(
    rules_bundle: object | None,
    triggered_conflict_ids: list[str] | set[str] | tuple[str, ...],
) -> str | None:
    """Возвращает приоритетный target_mode ('hard_abstention' или 'weak_inference') для сработавших правил."""
    if rules_bundle is None or not triggered_conflict_ids:
        return None
    conflicts_map = getattr(rules_bundle, "conflicts", None)
    if not conflicts_map:
        return None
    modes: list[str] = []
    for cid in triggered_conflict_ids:
        spec = conflicts_map.get(cid)
        if spec is None:
            continue
        target_mode = getattr(spec, "target_mode", None)
        if isinstance(target_mode, str) and target_mode:
            modes.append(target_mode)
    raw_precedence = getattr(rules_bundle, "target_mode_precedence", None)
    if isinstance(raw_precedence, (list, tuple)) and raw_precedence:
        precedence = tuple(str(m) for m in raw_precedence if isinstance(m, str) and m)
    else:
        precedence = ("hard_abstention", "weak_inference")

    for mode in precedence:
        if mode in modes:
            return mode
    return None


def build_provenance_report(
    *,
    context: BiologicalContext,
    target: TargetSpec,
    observations: list[Observation],
    evidence_records: list[EvidenceRecord] | None = None,
    model_prior_notes: list[ModelPriorKnowledgeNote] | None = None,
    data_type: DataType | None = None,
    cell_composition_changed: bool | None = None,
    rules_bundle: object | None = None,
) -> ConflictAndProvenanceReport:
    ev_list = evidence_records or []
    prior_list = model_prior_notes or []
    conflicts = detect_conflicts(
        context=context,
        target=target,
        observations=observations,
        evidence_records=ev_list,
        data_type=data_type,
        cell_composition_changed=cell_composition_changed,
        rules_bundle=rules_bundle,
    )

    records: list[ProvenanceRecord] = []
    neg_items: list[ProvenanceRecord] = []

    for obs in observations:
        resolved = resolve_biological_entity(obs.entity)
        direction = obs.resolve_direction().value
        records.append(
            ProvenanceRecord(
                claim=f"{resolved.canonical_id} ({obs.level.value}) direction={direction}",
                source_type="user_observation",
                source_id=obs.observation_id,
                generated_by=obs.source or "user_upload",
                citable_as_evidence=True,
                requires_curator_review=False,
            )
        )

    retracted_toks, no_effect_toks, not_rep_toks, refuted_toks = _negative_tokens_from_bundle(rules_bundle)
    all_neg_tokens = (*retracted_toks, *no_effect_toks, *not_rep_toks, *refuted_toks)
    for ev in ev_list:
        neg_status: NegativeEvidenceStatus | None = None
        is_neg = bool(ev.contradicts_hypothesis_ids) or any(
            token in f"{ev.claim_summary} {ev.evidence_type}".lower()
            for token in all_neg_tokens
        )
        if is_neg:
            neg_status = classify_negative_evidence(ev, rules_bundle=rules_bundle)
        rec = ProvenanceRecord(
            claim=ev.claim_summary,
            source_type="evidence_record",
            source_id=ev.evidence_id,
            generated_by=ev.assertion_method,
            citable_as_evidence=ev.curated and neg_status != NegativeEvidenceStatus.RETRACTED,
            requires_curator_review=not ev.curated or neg_status == NegativeEvidenceStatus.RETRACTED,
            negative_evidence_status=neg_status,
        )
        records.append(rec)
        if neg_status is not None:
            neg_items.append(rec)

    for note in prior_list:
        records.append(
            ProvenanceRecord(
                claim=note.description,
                source_type="model_prior_knowledge",
                source_id=note.note_id,
                generated_by="llm_prior",
                citable_as_evidence=False,
                requires_curator_review=True,
            )
        )

    return ConflictAndProvenanceReport(
        conflicts=conflicts,
        negative_evidence_items=neg_items,
        provenance_records=records,
    )
