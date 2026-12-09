from __future__ import annotations

from collections.abc import Mapping

from collections import defaultdict
from pathlib import Path

from hypothesis_engine_v0_1.il1_hypoxia_pilot import evaluate_il6_hypoxia_pilot
import sys as _sys

try:
    from rules_loader import LoadedRulesBundle, load_rules_bundle, compute_rules_bundle_hash
except ModuleNotFoundError:
    _repo_root = str(Path(__file__).resolve().parent.parent)
    if _repo_root not in _sys.path:
        _sys.path.insert(0, _repo_root)
    from rules_loader import LoadedRulesBundle, load_rules_bundle, compute_rules_bundle_hash
from hypothesis_engine_v0_1.conflict_detector import evaluate_rule_conflicts, resolve_rule_conflict_target_mode
from hypothesis_engine_v0_1.evidence_scoring import (
    DEFAULT_HIGH_THRESHOLD,
    DEFAULT_MODERATE_THRESHOLD,
    EvidenceTier,
    map_score_to_tier,
    score_evidence_from_signals,
)
from hypothesis_engine_v0_1.evidence_tier_calibration import CalibrationContext, calibrate_tier
from hypothesis_engine_v0_1.schemas import (
    BiologicalContext,
    DataStatus,
    DataType,
    DecisionStatus,
    DiscriminatingMeasurement,
    EvidenceStatus,
    HypothesisEngineInput,
    HypothesisEngineOutput,
    PilotAnalysis,
    HypothesisEvaluation,
    InferenceMode,
    MeasurementLevel,
    Observation,
    PairwiseRelation,
    PairwiseRelationType,
    ProgramPanel,
    ProgramStatus,
    RuleConflict,
    SignalDirection,
    parse_oxygen_percent,
)

RULE_SET_VERSION = "IL6_hypoxia_macrophage_v0.1"

STATUS_PRECEDENCE: dict[DataStatus, int] = {
    DataStatus.CONTRADICTED: 5,
    DataStatus.NOT_SUPPORTED_BY_DATA: 4,
    DataStatus.SUPPORTED: 3,
    DataStatus.COMPATIBLE: 2,
    DataStatus.NOT_ASSESSED: 1,
}

HYPOTHESIS_NAMES: dict[str, str] = {
    "H1": "TNF / NF-kB-dependent inflammatory activation",
    "H2": "HIF / stress-dependent activation",
    "H3": "Orthogonal macrophage functional-state shift",
    "H4": "Cell-composition shift",
}


def _is_missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and value.strip() == "":
        return True
    return False


def _find_missing_mandatory_fields(payload: HypothesisEngineInput) -> list[str]:
    missing: list[str] = []
    if _is_missing(payload.context.organism):
        missing.append("context.organism")
    if _is_missing(payload.context.cell_type):
        missing.append("context.cell_type")
    if _is_missing(payload.target.entity):
        missing.append("target.entity")
    if payload.target.level == MeasurementLevel.NOT_SPECIFIED:
        missing.append("target.level")
    if _is_missing(payload.context.study_design.control):
        missing.append("context.study_design.control")
    return missing


def _find_missing_context_fields(payload: HypothesisEngineInput) -> list[str]:
    ctx: BiologicalContext = payload.context
    missing: list[str] = []
    if _is_missing(ctx.timepoint) and payload.timepoint_known is not True:
        missing.append("context.timepoint")
    if _is_missing(ctx.tissue):
        missing.append("context.tissue")
    if _is_missing(ctx.cell_subtype):
        missing.append("context.cell_subtype")
    if _is_missing(ctx.condition.oxygen):
        missing.append("context.condition.oxygen")
    if _is_missing(ctx.condition.oxygen_level):
        missing.append("context.condition.oxygen_level")
    if _is_missing(ctx.condition.duration):
        missing.append("context.condition.duration")
    if _is_missing(ctx.condition.stimulus):
        missing.append("context.condition.stimulus")
    if _is_missing(ctx.study_design.replicates):
        missing.append("context.study_design.replicates")
    if _is_missing(ctx.study_design.batch):
        missing.append("context.study_design.batch")
    if payload.data_type is None:
        missing.append("data_type")
    return missing


def _find_context_conflicts(
    payload: HypothesisEngineInput,
    rules_bundle: object | None = None,
) -> list[str]:
    conflicts: list[str] = []
    ox_cfg = getattr(rules_bundle, "oxygen_thresholds", None) if rules_bundle is not None else None
    hyp_tok = str(getattr(ox_cfg, "engine_hypoxia_condition_token", "hypoxia")).lower()
    hyp_pct_min = float(getattr(ox_cfg, "engine_hypoxia_pct_min", 10.0))
    norm_tok = str(getattr(ox_cfg, "engine_normoxia_condition_token", "normoxia")).lower()
    norm_pct_max = float(getattr(ox_cfg, "engine_normoxia_pct_max", 5.0))

    oxygen = (payload.context.condition.oxygen or "").strip().lower()
    oxygen_level = payload.context.condition.oxygen_level
    pct = parse_oxygen_percent(oxygen_level)

    if hyp_tok in oxygen and pct is not None and pct >= hyp_pct_min:
        conflicts.append(
            f"Mandatory context conflict: condition.oxygen is '{payload.context.condition.oxygen}' "
            f"while oxygen_level has {pct:g}% O2 (>= {hyp_pct_min:g}%)."
        )
    if norm_tok in oxygen and pct is not None and pct <= norm_pct_max:
        conflicts.append(
            f"Mandatory context conflict: condition.oxygen is '{payload.context.condition.oxygen}' "
            f"while oxygen_level has {pct:g}% O2 (<= {norm_pct_max:g}%)."
        )
    if payload.timepoint_known is False and not _is_missing(payload.context.timepoint):
        conflicts.append(
            "Context conflict: timepoint_known is explicitly false while context.timepoint is populated."
        )
    return conflicts


def _resolve_timepoint_known(payload: HypothesisEngineInput) -> bool:
    if payload.timepoint_known is not None:
        return payload.timepoint_known
    if not _is_missing(payload.context.timepoint):
        return True
    return any(not _is_missing(obs.timepoint) for obs in payload.observations)


def _group_observations_by_timepoint_and_entity(
    observations: list[Observation],
    default_timepoint: str | None,
) -> tuple[dict[str, dict[str, list[SignalDirection]]], list[str]]:
    grouped: dict[str, dict[str, list[SignalDirection]]] = defaultdict(lambda: defaultdict(list))
    conflicts: list[str] = []

    for obs in observations:
        tp = obs.timepoint.strip() if obs.timepoint else (default_timepoint or "__UNSPECIFIED__")
        direction = obs.resolve_direction()
        entity_key = obs.entity.strip().upper()
        grouped[tp][entity_key].append(direction)

    for tp, by_entity in grouped.items():
        for entity_key, dirs in by_entity.items():
            active = {d for d in dirs if d in {SignalDirection.UP, SignalDirection.DOWN}}
            if SignalDirection.UP in active and SignalDirection.DOWN in active:
                conflicts.append(
                    f"Conflicting directions for '{entity_key}' at timepoint '{tp}': both UP and DOWN observed."
                )

    return grouped, conflicts


def _evaluate_program(
    panel: ProgramPanel,
    observations: list[Observation],
    default_timepoint: str | None,
) -> ProgramStatus:
    grouped, _ = _group_observations_by_timepoint_and_entity(observations, default_timepoint)
    if not grouped:
        return ProgramStatus.NOT_MEASURED

    timepoint_keys = sorted(grouped.keys())
    per_tp_statuses: list[ProgramStatus] = []

    for tp in timepoint_keys:
        by_entity = grouped[tp]
        core_up = 0
        core_down = 0
        core_unchanged = 0
        core_measured = 0

        for marker in panel.core_markers:
            dirs = by_entity.get(marker.upper(), [])
            valid_dirs = [d for d in dirs if d != SignalDirection.NOT_MEASURED]
            if not valid_dirs:
                continue
            if SignalDirection.AMBIGUOUS in valid_dirs and len(valid_dirs) == 1:
                continue
            core_measured += 1
            if SignalDirection.UP in valid_dirs:
                core_up += 1
            elif SignalDirection.DOWN in valid_dirs:
                core_down += 1
            elif SignalDirection.UNCHANGED in valid_dirs:
                core_unchanged += 1

        supp_up = 0
        supp_down = 0
        supp_unchanged = 0
        supp_measured = 0

        for marker in panel.supporting_markers:
            dirs = by_entity.get(marker.upper(), [])
            valid_dirs = [d for d in dirs if d != SignalDirection.NOT_MEASURED]
            if not valid_dirs:
                continue
            if SignalDirection.AMBIGUOUS in valid_dirs and len(valid_dirs) == 1:
                continue
            supp_measured += 1
            if SignalDirection.UP in valid_dirs:
                supp_up += 1
            elif SignalDirection.DOWN in valid_dirs:
                supp_down += 1
            elif SignalDirection.UNCHANGED in valid_dirs:
                supp_unchanged += 1

        total_measured = core_measured + supp_measured
        total_up = core_up + supp_up
        total_down = core_down + supp_down
        total_unchanged = core_unchanged + supp_unchanged

        if total_measured == 0:
            per_tp_statuses.append(ProgramStatus.NOT_MEASURED)
        elif core_up >= panel.min_core_up and total_up >= panel.min_total_up:
            per_tp_statuses.append(ProgramStatus.UP)
        elif total_down == total_measured and total_down > 0:
            per_tp_statuses.append(ProgramStatus.DOWN)
        elif total_unchanged == total_measured and total_measured >= panel.min_measured_for_unchanged:
            per_tp_statuses.append(ProgramStatus.UNCHANGED)
        else:
            per_tp_statuses.append(ProgramStatus.INDETERMINATE)

    non_not_measured = [s for s in per_tp_statuses if s != ProgramStatus.NOT_MEASURED]
    if not non_not_measured:
        return ProgramStatus.NOT_MEASURED
    return non_not_measured[-1]


def _derive_evidence_details(
    payload: HypothesisEngineInput,
    rules_bundle: object | None = None,
) -> tuple[dict[str, EvidenceStatus], dict[str, bool], dict[str, list[str]], dict[str, list[str]]]:
    hypothesis_ids = _resolve_hypothesis_ids(rules_bundle)
    statuses: dict[str, EvidenceStatus] = {h_id: EvidenceStatus.NOT_ASSESSED for h_id in hypothesis_ids}
    conflicts: dict[str, bool] = {h_id: False for h_id in hypothesis_ids}
    supporting: dict[str, list[str]] = {h_id: [] for h_id in hypothesis_ids}
    contradicting: dict[str, list[str]] = {h_id: [] for h_id in hypothesis_ids}

    for rec in payload.evidence_records:
        if not rec.curated:
            continue
        for h_id in rec.supports_hypothesis_ids:
            if h_id in supporting:
                supporting[h_id].append(rec.evidence_id)
        for h_id in rec.contradicts_hypothesis_ids:
            if h_id in contradicting:
                contradicting[h_id].append(rec.evidence_id)

    for h_id in hypothesis_ids:
        has_sup = bool(supporting[h_id])
        has_con = bool(contradicting[h_id])
        if has_sup and has_con:
            conflicts[h_id] = True
            statuses[h_id] = EvidenceStatus.CONTRADICTED
        elif has_con:
            statuses[h_id] = EvidenceStatus.CONTRADICTED
        elif has_sup:
            statuses[h_id] = EvidenceStatus.SUPPORTED
        else:
            statuses[h_id] = EvidenceStatus.NOT_ASSESSED

    return statuses, conflicts, supporting, contradicting


def _record_status_proposal(
    proposals_by_h: dict[str, list[tuple[str, DataStatus, str]]],
    h_id: str,
    rule_id: str,
    status: DataStatus,
    reason: str,
) -> None:
    proposals_by_h[h_id].append((rule_id, status, reason))


def _merge_hypothesis_proposals(
    h_id: str,
    proposals: list[tuple[str, DataStatus, str]],
    evidence_status: EvidenceStatus,
    evidence_conflict: bool,
    supporting_ids: list[str],
    contradicting_ids: list[str],
    rules_bundle: object | None = None,
) -> tuple[HypothesisEvaluation, list[RuleConflict]]:
    generated_conflicts: list[RuleConflict] = []

    if not proposals:
        return (
            HypothesisEvaluation(
                hypothesis_id=h_id,
                name=_resolve_hypothesis_title(h_id, rules_bundle),
                evidence_status=evidence_status,
                evidence_conflict=evidence_conflict,
                supporting_evidence=supporting_ids,
                contradicting_evidence=contradicting_ids,
                data_status=DataStatus.NOT_ASSESSED,
                decision_status=DecisionStatus.NOT_ASSESSED,
                rule_conflict=False,
                applied_rules=[],
                resolution=None,
                rationale="No deterministic rule matched; fallback to not_assessed.",
            ),
            generated_conflicts,
        )

    applied_rules = [p[0] for p in proposals]
    informative_proposals = [p for p in proposals if p[1] != DataStatus.NOT_ASSESSED]

    if not informative_proposals:
        _, fallback_status, fallback_reason = proposals[-1]
        return (
            HypothesisEvaluation(
                hypothesis_id=h_id,
                name=_resolve_hypothesis_title(h_id, rules_bundle),
                evidence_status=evidence_status,
                evidence_conflict=evidence_conflict,
                supporting_evidence=supporting_ids,
                contradicting_evidence=contradicting_ids,
                data_status=fallback_status,
                decision_status=DecisionStatus.NOT_ASSESSED,
                rule_conflict=False,
                applied_rules=applied_rules,
                resolution=None,
                rationale=fallback_reason,
            ),
            generated_conflicts,
        )

    active_precedence = _resolve_status_precedence(rules_bundle)
    sorted_informative = sorted(
        informative_proposals, key=lambda item: active_precedence.get(item[1], STATUS_PRECEDENCE[item[1]]), reverse=True
    )
    winning_rule, winning_status, winning_reason = sorted_informative[0]
    distinct_informative_statuses = {p[1] for p in informative_proposals}
    has_conflict = len(distinct_informative_statuses) > 1

    resolution_text: str | None = None
    if has_conflict:
        losing_proposals = [p for p in informative_proposals if p[1] != winning_status]
        losing_rules = [p[0] for p in losing_proposals]
        losing_statuses = sorted({p[1].value for p in losing_proposals})
        resolution_text = (
            f"Retained {winning_status.value} ({winning_rule}) over {', '.join(losing_statuses)} "
            f"({', '.join(losing_rules)}); conflict recorded without silent overwrite."
        )
        for loser_rule, loser_status, _ in losing_proposals:
            generated_conflicts.append(
                RuleConflict(
                    rule_ids=sorted({winning_rule, loser_rule}),
                    affected_hypothesis_ids=[h_id],
                    selected_status=winning_status,
                    discarded_status=loser_status,
                    reason=resolution_text,
                )
            )

    return (
        HypothesisEvaluation(
            hypothesis_id=h_id,
            name=_resolve_hypothesis_title(h_id, rules_bundle),
            evidence_status=evidence_status,
            evidence_conflict=evidence_conflict,
            supporting_evidence=supporting_ids,
            contradicting_evidence=contradicting_ids,
            data_status=winning_status,
            decision_status=DecisionStatus.NOT_ASSESSED,
            rule_conflict=has_conflict,
            applied_rules=applied_rules,
            resolution=resolution_text,
            rationale=winning_reason,
        ),
        generated_conflicts,
    )



def _compute_signal_calibration_score(
    evaluation: HypothesisEvaluation,
    context: CalibrationContext,
    has_conflict: bool,
) -> float:
    curated_records = len(evaluation.supporting_evidence) + len(evaluation.contradicting_evidence)
    unresolved_contra = bool(
        has_conflict
        or context.has_unresolved_contradiction
        or len(evaluation.contradicting_evidence) > 0
    )
    signal_score = score_evidence_from_signals(
        data_status=evaluation.data_status,
        evidence_status=evaluation.evidence_status,
        has_perturbation=context.has_perturbation,
        context_matched=context.context_matched,
        readout_matched=context.readout_matched,
        curated_records=curated_records,
        has_unresolved_contradiction=unresolved_contra,
        high_epistemic_uncertainty=context.high_epistemic_uncertainty,
    )
    return round(min(1.0, max(0.0, signal_score)), 4)


def _compute_calibration_score(
    data_status: DataStatus,
    evidence_status: EvidenceStatus,
    supporting_count: int,
    contradicting_count: int,
    has_conflict: bool,
) -> float:
    base_map: dict[DataStatus, float] = {
        DataStatus.SUPPORTED: 0.90,
        DataStatus.COMPATIBLE: 0.80,
        DataStatus.NOT_SUPPORTED_BY_DATA: 0.20,
        DataStatus.CONTRADICTED: 0.10,
        DataStatus.NOT_ASSESSED: 0.0,
    }
    score = base_map.get(data_status, 0.0)
    if score == 0.0 and evidence_status == EvidenceStatus.SUPPORTED:
        score = 0.85
    elif score == 0.0 and evidence_status == EvidenceStatus.PLAUSIBLE:
        score = 0.55
    elif score == 0.0 and evidence_status == EvidenceStatus.CONTRADICTED:
        score = 0.15

    if supporting_count > 0 and contradicting_count == 0 and score > 0.0:
        score = min(1.0, score + 0.05)
    if contradicting_count > 0 or has_conflict:
        score = max(0.0, score - 0.15)
    return round(min(1.0, max(0.0, score)), 4)


def _apply_hypothesis_calibration(
    evaluation: HypothesisEvaluation,
    context: CalibrationContext,
    has_conflict: bool,
) -> HypothesisEvaluation:
    score = _compute_calibration_score(
        data_status=evaluation.data_status,
        evidence_status=evaluation.evidence_status,
        supporting_count=len(evaluation.supporting_evidence),
        contradicting_count=len(evaluation.contradicting_evidence),
        has_conflict=has_conflict,
    )
    signal_score = _compute_signal_calibration_score(
        evaluation=evaluation,
        context=context,
        has_conflict=has_conflict,
    )
    _ = map_score_to_tier(
        signal_score,
        moderate_threshold=DEFAULT_MODERATE_THRESHOLD,
        high_threshold=DEFAULT_HIGH_THRESHOLD,
    )
    cal = calibrate_tier(score, context=context)
    return evaluation.model_copy(
        update={
            "calibrated_tier": cal.calibrated_tier,
            "calibration_reasons": list(cal.reasons),
        }
    )



def _resolve_status_precedence(rules_bundle: object | None) -> dict[DataStatus, int]:
    resolved = dict(STATUS_PRECEDENCE)
    raw_map = getattr(rules_bundle, "status_precedence", None) if rules_bundle is not None else None
    if isinstance(raw_map, Mapping):
        for key, rank in raw_map.items():
            matched_status: DataStatus | None = None
            key_str = str(key).strip().lower()
            for status_member in DataStatus:
                if status_member.value.lower() == key_str or status_member.name.lower() == key_str:
                    matched_status = status_member
                    break
            if matched_status is not None:
                resolved[matched_status] = int(rank)
    return resolved


def _resolve_hypothesis_ids(rules_bundle: object | None) -> list[str]:
    raw_hyps = getattr(rules_bundle, "hypotheses", None) if rules_bundle is not None else None
    if isinstance(raw_hyps, Mapping) and raw_hyps:
        return list(raw_hyps.keys())
    return list(HYPOTHESIS_NAMES.keys())


def _resolve_hypothesis_title(h_id: str, rules_bundle: object | None) -> str:
    raw_hyps = getattr(rules_bundle, "hypotheses", None) if rules_bundle is not None else None
    if isinstance(raw_hyps, Mapping) and h_id in raw_hyps:
        spec = raw_hyps[h_id]
        title = getattr(spec, "title", None)
        if isinstance(title, str) and title.strip():
            return title.strip()
        if isinstance(spec, Mapping):
            mapped_title = spec.get("title")
            if isinstance(mapped_title, str) and mapped_title.strip():
                return mapped_title.strip()
    return HYPOTHESIS_NAMES.get(h_id, h_id)


def _resolve_rule_set_version(rules_bundle: object | None) -> str:
    governance = getattr(rules_bundle, "governance", None) if rules_bundle is not None else None
    if governance is not None:
        rule_set_id = getattr(governance, "rule_set_id", None)
        version = getattr(governance, "version", None)
        if isinstance(rule_set_id, str) and rule_set_id.strip():
            if isinstance(version, str) and version.strip():
                return f"{rule_set_id.strip()}_v{version.strip()}"
            return rule_set_id.strip()
    return RULE_SET_VERSION



def _build_discriminating_measurements(
    payload: HypothesisEngineInput,
    program_statuses: dict[str, ProgramStatus],
    rules_bundle: object | None = None,
) -> list[DiscriminatingMeasurement]:
    is_bulk = payload.data_type in {DataType.BULK_RNA_SEQ, DataType.BULK_TISSUE_RNA_SEQ}
    items: list[DiscriminatingMeasurement] = []
    priority = 1
    nfkb_both_up = (
        program_statuses.get("NFKB_ACTIVITY") == ProgramStatus.UP
        and program_statuses.get("NFKB_TARGET_PROGRAM") == ProgramStatus.UP
    )
    bundle_specs = getattr(rules_bundle, "discriminating_measurements", None) if rules_bundle is not None else None
    if bundle_specs:
        for spec in bundle_specs:
            should_add = False
            if getattr(spec, "always", False):
                should_add = True
            elif getattr(spec, "when_bulk_and_composition_unknown_or_changed", False):
                should_add = bool(is_bulk and payload.cell_composition_changed is not False)
            elif getattr(spec, "when_nfkb_not_both_up", False):
                should_add = not nfkb_both_up
            else:
                prog_key = getattr(spec, "when_program_not_up", None)
                if isinstance(prog_key, str) and prog_key:
                    should_add = program_statuses.get(prog_key) != ProgramStatus.UP
            if should_add:
                items.append(
                    DiscriminatingMeasurement(
                        measurement_id=spec.measurement_id,
                        priority=priority,
                        measurement=spec.measurement,
                        recommended_assays=list(spec.recommended_assays),
                        discriminates=list(spec.discriminates),
                        rationale=spec.rationale,
                    )
                )
                priority += 1
        return items

    if is_bulk and payload.cell_composition_changed is not True:
        items.append(
            DiscriminatingMeasurement(
                measurement_id="M_CELL_COMPOSITION",
                priority=priority,
                measurement="Cell population composition",
                recommended_assays=["scRNA-seq", "flow_cytometry"],
                discriminates=["H4", "H1", "H2", "H3"],
                rationale="Bulk signal can reflect changes in cell-type proportions rather than per-cell activation.",
            )
        )
        priority += 1

    if program_statuses.get("HIF_PROGRAM") != ProgramStatus.UP:
        items.append(
            DiscriminatingMeasurement(
                measurement_id="M_HIF_PROGRAM",
                priority=priority,
                measurement="HIF transcriptional program and HIF1A stabilization",
                recommended_assays=["qPCR", "RNA-seq", "immunoblot"],
                discriminates=["H2", "H1"],
                rationale="Evaluates canonical hypoxic pathway induction across defined timepoints.",
            )
        )
        priority += 1

    nfkb_ok = (
        program_statuses.get("NFKB_ACTIVITY") == ProgramStatus.UP
        and program_statuses.get("NFKB_TARGET_PROGRAM") == ProgramStatus.UP
    )
    if not nfkb_ok:
        items.append(
            DiscriminatingMeasurement(
                measurement_id="M_NFKB_PROGRAM",
                priority=priority,
                measurement="NF-kB activity and canonical core target panel (NFKBIA, TNFAIP3)",
                recommended_assays=["immunofluorescence", "immunoblot", "qPCR"],
                discriminates=["H1", "H2"],
                rationale="Separates direct NF-kB pathway engagement from HIF-driven responses.",
            )
        )
        priority += 1

    if program_statuses.get("ORTHOGONAL_MACROPHAGE_STATE_PROGRAM") != ProgramStatus.UP:
        items.append(
            DiscriminatingMeasurement(
                measurement_id="M_ORTHOGONAL_STATE",
                priority=priority,
                measurement="Orthogonal macrophage functional-state markers",
                recommended_assays=["RNA-seq", "flow_cytometry", "metabolic_assay"],
                discriminates=["H3", "H1", "H2"],
                rationale="Tests non-HIF, non-NF-kB state shifts such as metabolic or differentiation changes.",
            )
        )
        priority += 1

    items.append(
        DiscriminatingMeasurement(
            measurement_id="M_PATHWAY_PERTURBATION",
            priority=priority,
            measurement="Pathway-specific perturbation with time-resolved measurements",
            recommended_assays=["targeted_perturbation", "ELISA", "qPCR"],
            discriminates=["H1", "H2"],
            rationale="Causal attribution requires perturbation, while accounting for HIF / NF-kB cross-talk.",
        )
    )

    return items


def _build_pairwise_relations(
    evaluations: dict[str, HypothesisEvaluation],
    program_statuses: dict[str, ProgramStatus],
    measurements: list[DiscriminatingMeasurement],
) -> list[PairwiseRelation]:
    measurement_by_id = {m.measurement_id: m.measurement_id for m in measurements}
    relations: list[PairwiseRelation] = []

    h1 = evaluations["H1"]
    h2 = evaluations["H2"]
    h3 = evaluations["H3"]
    h4 = evaluations["H4"]

    nfkb_act = program_statuses["NFKB_ACTIVITY"]
    relations.append(evaluate_pairwise_relation(h1, h2, program_statuses, measurement_by_id))
    relations.append(evaluate_pairwise_relation(h1, h4, program_statuses, measurement_by_id))
    relations.append(evaluate_pairwise_relation(h2, h4, program_statuses, measurement_by_id))
    relations.append(evaluate_pairwise_relation(h1, h3, program_statuses, measurement_by_id))
    return relations


def evaluate_pairwise_relation(
    first: HypothesisEvaluation,
    second: HypothesisEvaluation,
    program_statuses: dict[str, ProgramStatus],
    measurement_by_id: dict[str, str],
) -> PairwiseRelation:
    pair_ids = (first.hypothesis_id, second.hypothesis_id)
    if pair_ids == ("H1", "H2"):
        nfkb_act = program_statuses["NFKB_ACTIVITY"]
        nfkb_tgt = program_statuses["NFKB_TARGET_PROGRAM"]
        hif_prog = program_statuses["HIF_PROGRAM"]
        _cond_l556: bool = (first.data_status == DataStatus.COMPATIBLE and second.data_status == DataStatus.COMPATIBLE and nfkb_act == ProgramStatus.UP and nfkb_tgt == ProgramStatus.UP and hif_prog == ProgramStatus.UP)
        if _cond_l556:
            return PairwiseRelation(
                hypotheses=("H1", "H2"),
                relation=PairwiseRelationType.NON_EXCLUSIVE_NOT_SEPARABLE,
                reason=(
                    "HIF and NF-kB may cooperate and cross-regulate; current data cannot "
                    "apportion their relative contributions to IL6 elevation."
                ),
                discriminating_measurement_id=measurement_by_id.get("M_PATHWAY_PERTURBATION"),
            )
        if {first.data_status, second.data_status} & {DataStatus.COMPATIBLE, DataStatus.SUPPORTED} and (
            DataStatus.NOT_SUPPORTED_BY_DATA in {first.data_status, second.data_status}
            or DataStatus.CONTRADICTED in {first.data_status, second.data_status}
        ):
            return PairwiseRelation(
                hypotheses=("H1", "H2"),
                relation=PairwiseRelationType.DISTINGUISHABLE_WITH_CURRENT_DATA,
                reason=(
                    "Current data distinguish H1 and H2 under the evaluated conditions "
                    "(one shows compatible/supported signal while the other is not supported or opposed)."
                ),
                discriminating_measurement_id=measurement_by_id.get("M_PATHWAY_PERTURBATION"),
            )
        return PairwiseRelation(
            hypotheses=("H1", "H2"),
            relation=PairwiseRelationType.NOT_ASSESSED,
            reason="Insufficient paired evidence to establish separation or non-separable co-contribution.",
            discriminating_measurement_id=measurement_by_id.get("M_NFKB_PROGRAM"),
        )

    if second.hypothesis_id == "H4" and first.hypothesis_id in {"H1", "H2"}:
        if first.data_status in {DataStatus.COMPATIBLE, DataStatus.SUPPORTED} and second.data_status in {
            DataStatus.COMPATIBLE,
            DataStatus.SUPPORTED,
        }:
            return PairwiseRelation(
                hypotheses=(first.hypothesis_id, "H4"),
                relation=PairwiseRelationType.INDISTINGUISHABLE_WITH_CURRENT_DATA,
                reason=(
                    f"Both {first.hypothesis_id} and H4 are consistent with bulk data; "
                    "cell-level resolution is required to separate per-cell activation from composition shift."
                ),
                discriminating_measurement_id=measurement_by_id.get("M_CELL_COMPOSITION"),
            )
        return PairwiseRelation(
            hypotheses=(first.hypothesis_id, "H4"),
            relation=PairwiseRelationType.NOT_ASSESSED,
            reason=f"Insufficient paired data to separate {first.hypothesis_id} and H4.",
            discriminating_measurement_id=measurement_by_id.get("M_CELL_COMPOSITION"),
        )

    if first.data_status in {DataStatus.COMPATIBLE, DataStatus.SUPPORTED} and second.data_status in {
        DataStatus.COMPATIBLE,
        DataStatus.SUPPORTED,
    }:
        return PairwiseRelation(
            hypotheses=("H1", "H3"),
            relation=PairwiseRelationType.NON_EXCLUSIVE_NOT_SEPARABLE,
            reason="Both NF-kB and orthogonal macrophage-state shifts may co-occur without mutual exclusion.",
            discriminating_measurement_id=measurement_by_id.get("M_PATHWAY_PERTURBATION"),
        )
    return PairwiseRelation(
        hypotheses=("H1", "H3"),
        relation=PairwiseRelationType.NOT_ASSESSED,
        reason="Insufficient paired data to compare H1 and H3.",
        discriminating_measurement_id=measurement_by_id.get("M_ORTHOGONAL_STATE"),
    )


def _resolve_pilot_fields(payload: HypothesisEngineInput):
    res = evaluate_il6_hypoxia_pilot(payload.model_dump())
    if res.get("mode") == "hard_abstention":
        return None, None
    return res.get("il1_pathway"), res.get("hypotheses")


def _build_pilot_analysis(
    pilot_il1: object,
    pilot_hyps: object,
) -> PilotAnalysis | None:
    if pilot_il1 is None and pilot_hyps is None:
        return None
    return PilotAnalysis(
        il1_pathway=pilot_il1,  # type: ignore[arg-type]
        pilot_hypotheses=pilot_hyps,  # type: ignore[arg-type]
    )


_DEFAULT_RULES_BUNDLE: LoadedRulesBundle | None = None


def get_default_rules_bundle(rules_bundle: LoadedRulesBundle | None = None) -> LoadedRulesBundle:
    global _DEFAULT_RULES_BUNDLE
    if rules_bundle is not None:
        return rules_bundle
    if _DEFAULT_RULES_BUNDLE is None:
        default_rules_dir = Path(__file__).resolve().parent.parent / "rules"
        _DEFAULT_RULES_BUNDLE = load_rules_bundle(default_rules_dir)
    return _DEFAULT_RULES_BUNDLE


def _extract_mapping(bundle: LoadedRulesBundle, attr_name: str) -> dict[str, object]:
    raw = getattr(bundle, attr_name, None)
    if isinstance(raw, dict):
        return raw
    return {}


def _extract_spec_field(spec: object, field_names: tuple[str, ...]) -> str | None:
    for name in field_names:
        val = getattr(spec, name, None) if not isinstance(spec, dict) else spec.get(name)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _rule_rationale(bundle: LoadedRulesBundle, rule_id: str, fallback: str) -> str:
    rules_map = _extract_mapping(bundle, "rules")
    spec = rules_map.get(rule_id)
    if spec is None:
        return fallback
    template = _extract_spec_field(spec, ("rationale_template", "rationale", "description"))
    if template is None or "{" in template or "}" in template:
        return fallback
    return template


def _limitation_text(bundle: LoadedRulesBundle, limitation_id: str, fallback: str) -> str:
    lims_map = _extract_mapping(bundle, "limitations")
    spec = lims_map.get(limitation_id)
    if spec is None:
        return fallback
    text_val = _extract_spec_field(spec, ("text", "message", "description"))
    if text_val is None or "{" in text_val or "}" in text_val:
        return fallback
    return text_val


def _resolve_program_panel(
    panel: ProgramPanel,
    bundle: LoadedRulesBundle,
) -> ProgramPanel:
    programs_map = _extract_mapping(bundle, "programs")
    prog_id = getattr(panel, "program_id", None)
    spec = programs_map.get(prog_id) if isinstance(prog_id, str) else None
    if spec is None:
        return panel

    def _int_override(field: str, current: int) -> int:
        raw_val = spec.get(field) if isinstance(spec, dict) else getattr(spec, field, None)
        if isinstance(raw_val, int) and not isinstance(raw_val, bool):
            return raw_val
        return current

    min_core_up = _int_override("min_core_up", panel.min_core_up)
    min_total_up = _int_override("min_total_up", panel.min_total_up)
    min_measured_un = _int_override("min_measured_for_unchanged", panel.min_measured_for_unchanged)
    _cond_l719: bool = (min_core_up == panel.min_core_up and min_total_up == panel.min_total_up and min_measured_un == panel.min_measured_for_unchanged)
    if _cond_l719:
        return panel
    return panel.model_copy(
        update={
            "min_core_up": min_core_up,
            "min_total_up": min_total_up,
            "min_measured_for_unchanged": min_measured_un,
        }
    )


def _spec_blocks_conditional(spec: object) -> bool:
    if isinstance(spec, dict):
        return spec.get("blocks_conditional_inference") is True
    return getattr(spec, "blocks_conditional_inference", None) is True


def _spec_text(spec: object) -> str | None:
    val = spec.get("text") if isinstance(spec, dict) else getattr(spec, "text", None)
    return val if isinstance(val, str) and val else None


def _resolve_limitation_text(bundle: object | None, limitation_id: str, fallback: str) -> str:
    lims_map = getattr(bundle, "limitations", None) or {}
    spec = lims_map.get(limitation_id)
    spec_text = getattr(spec, "text", None) if spec is not None else None
    if isinstance(spec_text, str) and spec_text.strip():
        return spec_text
    return fallback


def _has_blocking_limitation(limitations: list[object], bundle: LoadedRulesBundle) -> bool:
    lims_map = _extract_mapping(bundle, "limitations")
    blocked_texts: set[str] = set()
    for spec in lims_map.values():
        if _spec_blocks_conditional(spec):
            spec_t = _spec_text(spec)
            if spec_t is not None:
                blocked_texts.add(spec_t)

    for item in limitations:
        if isinstance(item, dict):
            if item.get("blocks_conditional_inference") is True:
                return True
            lim_id = item.get("limitation_id")
            item_text = item.get("text")
        elif isinstance(item, str):
            lim_id = None
            item_text = item
        else:
            if getattr(item, "blocks_conditional_inference", None) is True:
                return True
            lim_id = getattr(item, "limitation_id", None)
            item_text = getattr(item, "text", None)

        if isinstance(lim_id, str) and lim_id in lims_map and _spec_blocks_conditional(lims_map[lim_id]):
            return True
        if isinstance(item_text, str) and item_text in blocked_texts:
            return True
    return False


def _resolve_inference_mode(
    *,
    missing_mandatory: list[str],
    all_context_conflicts: list[object],
    missing_key_context_for_conditional: bool,
    has_blocking_conflict: bool,
    has_blocking_limitation: bool,
    has_direct_evidence_support: bool,
    has_data_support_or_compat: bool,
    has_data_distinguishability: bool,
    forced_target_mode: str | None = None,
) -> InferenceMode:
    if forced_target_mode == "weak_inference":
        return InferenceMode.WEAK_INFERENCE
    _cond_l799: bool = (not missing_mandatory and not all_context_conflicts and not missing_key_context_for_conditional and not has_blocking_conflict and not has_blocking_limitation and has_direct_evidence_support and has_data_support_or_compat and has_data_distinguishability)
    if _cond_l799:
        return InferenceMode.CONDITIONAL_INFERENCE
    return InferenceMode.WEAK_INFERENCE


def run_hypothesis_engine(
    payload: HypothesisEngineInput,
    rules_bundle: LoadedRulesBundle | None = None,
) -> HypothesisEngineOutput:
    bundle = get_default_rules_bundle(rules_bundle)
    _ = bundle.model_id
    _pilot_il1, _pilot_hyps = _resolve_pilot_fields(payload)
    missing_mandatory = _find_missing_mandatory_fields(payload)
    missing_context = _find_missing_context_fields(payload)
    context_conflicts = _find_context_conflicts(payload, bundle)
    obs_grouped, obs_conflicts = _group_observations_by_timepoint_and_entity(
        payload.observations, payload.context.timepoint
    )
    _ = obs_grouped
    all_context_conflicts = context_conflicts + obs_conflicts

    ev_statuses, ev_conflicts, ev_supporting, ev_contradicting = _derive_evidence_details(payload, bundle)

    if missing_mandatory or context_conflicts:
        reason_parts: list[str] = []
        if missing_mandatory:
            reason_parts.append(f"Missing mandatory fields: {', '.join(missing_mandatory)}.")
        if context_conflicts:
            reason_parts.extend(context_conflicts)
        return HypothesisEngineOutput(
            query_id=payload.query_id,
            scenario=payload.scenario,
            rule_set_version=_resolve_rule_set_version(bundle),
        rules_bundle_hash=compute_rules_bundle_hash(bundle),
            mode=InferenceMode.HARD_ABSTENTION,
            abstention_reason=" ".join(reason_parts),
            missing_mandatory_fields=missing_mandatory,
            missing_context_fields=missing_context,
            context_conflicts=all_context_conflicts,
            hypotheses={
                h_id: _apply_hypothesis_calibration(
                    HypothesisEvaluation(
                        hypothesis_id=h_id,
                        name=_resolve_hypothesis_title(h_id, bundle),
                        evidence_status=ev_statuses[h_id],
                        evidence_conflict=ev_conflicts[h_id],
                        supporting_evidence=ev_supporting[h_id],
                        contradicting_evidence=ev_contradicting[h_id],
                        data_status=DataStatus.NOT_ASSESSED,
                        decision_status=DecisionStatus.NOT_ASSESSED,
                    ),
                    context=CalibrationContext(
                        has_perturbation=False,
                        context_matched=False,
                        readout_matched=False,
                        has_unresolved_contradiction=ev_conflicts[h_id] or ev_statuses[h_id] == EvidenceStatus.CONTRADICTED,
                        high_epistemic_uncertainty=bool(missing_context),
                    ),
                    has_conflict=ev_conflicts[h_id],
                )
                for h_id in _resolve_hypothesis_ids(bundle)
            },
            limitations=[
                getattr(
                    getattr(bundle, "decision_status_policy", None),
                    "hard_abstention_limitation",
                    "Hard abstention triggered; hypothesis evaluation was not performed.",
                )
            ],
            model_prior_notes=list(payload.model_prior_notes),
            pilot_analysis=_build_pilot_analysis(_pilot_il1, _pilot_hyps),
        )

    nfkb_act = _evaluate_program(_resolve_program_panel(payload.nfkb_activity_panel, bundle), payload.observations, payload.context.timepoint)
    nfkb_tgt = _evaluate_program(payload.nfkb_target_panel, payload.observations, payload.context.timepoint)
    hif_prog = _evaluate_program(payload.hif_panel, payload.observations, payload.context.timepoint)
    orth_prog = _evaluate_program(
        payload.orthogonal_state_panel, payload.observations, payload.context.timepoint
    )

    program_statuses: dict[str, ProgramStatus] = {
        "NFKB_ACTIVITY": nfkb_act,
        "NFKB_TARGET_PROGRAM": nfkb_tgt,
        "HIF_PROGRAM": hif_prog,
        "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM": orth_prog,
    }
    for extra_panel in payload.extra_panels:
        program_statuses[extra_panel.program_id] = _evaluate_program(
            extra_panel, payload.observations, payload.context.timepoint
        )

    timepoint_known = _resolve_timepoint_known(payload)
    is_bulk = payload.data_type in {DataType.BULK_RNA_SEQ, DataType.BULK_TISSUE_RNA_SEQ}
    is_purified_macrophage = payload.data_type == DataType.PURIFIED_MACROPHAGE_CULTURE

    proposals_by_h: dict[str, list[tuple[str, DataStatus, str]]] = {
        h_id: [] for h_id in _resolve_hypothesis_ids(bundle)
    }
    limitations: list[str] = [
        "Causal attribution requires perturbation or intervention evidence.",
        "HIF and NF-kB pathways can cross-regulate.",
    ]
    for extra_panel in payload.extra_panels:
        extra_status = program_statuses.get(extra_panel.program_id)
        if extra_status == ProgramStatus.NOT_MEASURED:
            limitations.append(
                f"Extra panel '{extra_panel.program_id}' was not measured in current observations."
            )
        elif extra_status == ProgramStatus.INDETERMINATE:
            limitations.append(
                f"Extra panel '{extra_panel.program_id}' has indeterminate marker signals in current observations."
            )
        elif extra_status == ProgramStatus.UP:
            limitations.append(
                f"Extra panel '{extra_panel.program_id}' is active (UP); evaluate its contribution separately from core hypotheses."
            )
        elif extra_status == ProgramStatus.DOWN:
            limitations.append(
                f"Extra panel '{extra_panel.program_id}' is downregulated (DOWN); evaluate its suppression separately from core hypotheses."
            )

    if not timepoint_known:
        _ = _resolve_limitation_text(bundle, "L001", "Unknown timepoint.")
        tp_msg = (
            "Timepoint is unknown; transient signaling dynamics (such as NF-kB activation) "
            "cannot be temporally anchored."
        )
        if tp_msg not in limitations:
            limitations.append(tp_msg)

    if is_bulk and payload.cell_composition_changed is True:
        _record_status_proposal(
            proposals_by_h,
            "H4",
            "R001",
            DataStatus.COMPATIBLE,
            _rule_rationale(
                bundle,
                "R001",
                "Composition change in bulk data is compatible with a population-shift explanation, "
                "but does not by itself prove causality.",
            ),
        )
        limitations.append(
            "Bulk data shows composition change; per-cell attribution to H1-H3 remains limited without single-cell or sorted data."
        )
    elif is_bulk and payload.cell_composition_changed is None:
        limitations.append(
            "Bulk RNA-seq with unknown cell composition change: bulk signal cannot separate per-cell activation from composition shift."
        )

    _cond_l943: bool = (is_purified_macrophage and payload.cell_composition_changed is not True and hif_prog == ProgramStatus.UP and nfkb_tgt == ProgramStatus.UNCHANGED and timepoint_known)
    if _cond_l943:
        _record_status_proposal(
            proposals_by_h,
            "H2",
            "R002",
            DataStatus.COMPATIBLE,
            _rule_rationale(
                bundle,
                "R002",
                "HIF program is up under hypoxia with known timepoint, consistent with H2 but not proving causality.",
            ),
        )
        _record_status_proposal(
            proposals_by_h,
            "H1",
            "R002",
            DataStatus.NOT_SUPPORTED_BY_DATA,
            _rule_rationale(
                bundle,
                "R002",
                "NF-kB target program is unchanged at the known timepoint (does not exclude transient earlier activation).",
            ),
        )
        limitations.append(
            "NF-kB activation may be transient; an unchanged signature at the measured timepoint does not exclude earlier initiation."
        )

    _cond_l976: bool = (nfkb_act == ProgramStatus.UP and nfkb_tgt == ProgramStatus.UP and hif_prog == ProgramStatus.UP)
    if _cond_l976:
        for h_id in ("H1", "H2"):
            _record_status_proposal(
                proposals_by_h,
                h_id,
                "R003",
                DataStatus.COMPATIBLE,
                _rule_rationale(
                    bundle,
                    "R003",
                    "Both NF-kB and HIF programs are up; pathways may cooperate and are not separable from current data.",
                ),
            )

    _cond_l994: bool = (nfkb_act == ProgramStatus.UP and nfkb_tgt == ProgramStatus.UP and hif_prog != ProgramStatus.UP)
    if _cond_l994:
        _record_status_proposal(
            proposals_by_h,
            "H1",
            "R004",
            DataStatus.COMPATIBLE,
            _rule_rationale(
                bundle,
                "R004",
                "NF-kB activity and target program are up while HIF program is not elevated.",
            ),
        )
        if hif_prog == ProgramStatus.NOT_MEASURED:
            _record_status_proposal(
                proposals_by_h,
                "H2",
                "R004",
                DataStatus.NOT_ASSESSED,
                _rule_rationale(bundle, "R004", "HIF program was not measured."),
            )

    if orth_prog == ProgramStatus.UP and payload.cell_composition_changed is not True:
        _record_status_proposal(
            proposals_by_h,
            "H3",
            "R005",
            DataStatus.COMPATIBLE,
            _rule_rationale(
                bundle,
                "R005",
                "Orthogonal macrophage state program is up without confirmed composition shift.",
            ),
        )
    elif orth_prog == ProgramStatus.NOT_MEASURED:
        limitations.append("No orthogonal macrophage-state markers were measured to assess H3.")

    evaluations: dict[str, HypothesisEvaluation] = {}
    rule_conflicts: list[RuleConflict] = []

    has_perturbation_signal = any(
        "perturbation" in obs.observation_id.lower()
        or "perturbation" in obs.entity.lower()
        or "perturbation" in obs.assay.lower()
        for obs in payload.observations
    )
    context_ok = not missing_context and not all_context_conflicts
    bulk_ambiguous = is_bulk and payload.cell_composition_changed is None

    for h_id in _resolve_hypothesis_ids(bundle):
        ev, h_conflicts = _merge_hypothesis_proposals(
            h_id=h_id,
            proposals=proposals_by_h[h_id],
            evidence_status=ev_statuses[h_id],
            evidence_conflict=ev_conflicts[h_id],
            supporting_ids=ev_supporting[h_id],
            contradicting_ids=ev_contradicting[h_id],
            rules_bundle=bundle,
        )
        readout_ok = not bulk_ambiguous and (
            h_id != "H3" or orth_prog not in {ProgramStatus.NOT_MEASURED, ProgramStatus.INDETERMINATE}
        )
        unresolved_contra = (
            ev.evidence_conflict
            or ev.evidence_status == EvidenceStatus.CONTRADICTED
            or (ev.rule_conflict and ev.resolution is None)
        )
        high_unc = (not timepoint_known) or bool(missing_context) or (h_id == "H3" and orth_prog == ProgramStatus.NOT_MEASURED)
        evaluations[h_id] = _apply_hypothesis_calibration(
            ev,
            context=CalibrationContext(
                has_perturbation=has_perturbation_signal,
                context_matched=context_ok,
                readout_matched=readout_ok,
                has_unresolved_contradiction=unresolved_contra,
                high_epistemic_uncertainty=high_unc,
            ),
            has_conflict=ev.rule_conflict,
        )
        rule_conflicts.extend(h_conflicts)

    measurements = _build_discriminating_measurements(payload, program_statuses, bundle)
    pairwise_relations = _build_pairwise_relations(evaluations, program_statuses, measurements)

    has_non_separable_h1_h2 = any(
        rel.hypotheses == ("H1", "H2")
        and rel.relation == PairwiseRelationType.NON_EXCLUSIVE_NOT_SEPARABLE
        for rel in pairwise_relations
    )

    for h_id, ev in evaluations.items():
        if ev.data_status == DataStatus.CONTRADICTED:
            ev.decision_status = DecisionStatus.CONTRADICTED
        elif ev.data_status == DataStatus.NOT_ASSESSED:
            ev.decision_status = DecisionStatus.NOT_ASSESSED
        elif ev.data_status == DataStatus.NOT_SUPPORTED_BY_DATA:
            ev.decision_status = DecisionStatus.NOT_SUPPORTED_BY_DATA
        elif h_id == "H4" and ev.data_status == DataStatus.COMPATIBLE:
            ev.decision_status = DecisionStatus.WEAKLY_SUPPORTED
        elif h_id in {"H1", "H2"} and has_non_separable_h1_h2 and ev.data_status == DataStatus.COMPATIBLE:
            ev.decision_status = DecisionStatus.NON_EXCLUSIVE_NOT_SEPARABLE
        elif ev.data_status in {DataStatus.SUPPORTED, DataStatus.COMPATIBLE}:
            ev.decision_status = DecisionStatus.WEAKLY_SUPPORTED

    has_direct_evidence_support = any(
        status == EvidenceStatus.SUPPORTED for status in ev_statuses.values()
    )
    has_data_support_or_compat = any(
        ev.data_status in {DataStatus.SUPPORTED, DataStatus.COMPATIBLE}
        for ev in evaluations.values()
    )
    has_data_distinguishability = (
        any(
            rel.relation
            in {
                PairwiseRelationType.DISTINGUISHABLE_WITH_CURRENT_DATA,
                PairwiseRelationType.INDISTINGUISHABLE_WITH_CURRENT_DATA,
            }
            for rel in pairwise_relations
        )
        or any(ev.data_status == DataStatus.NOT_SUPPORTED_BY_DATA for ev in evaluations.values())
    )
    matched_rule_conflicts = evaluate_rule_conflicts(
        bundle,
        observations=payload.observations,
        program_statuses=program_statuses,
        active_hypotheses={
            h_id for h_id, ev_item in evaluations.items() if ev_item.data_status == DataStatus.SUPPORTED
        },
    )
    triggered_rule_ids = [
        item.description.split("]", 1)[0].lstrip("[")
        for item in matched_rule_conflicts
        if item.description.startswith("[") and "]" in item.description
    ]
    forced_target_mode = resolve_rule_conflict_target_mode(bundle, triggered_rule_ids)
    has_blocking_conflict = (
        bool(rule_conflicts)
        or any(ev_conflicts.values())
        or bool(all_context_conflicts)
    )
    blocking_limitation = _has_blocking_limitation(limitations, bundle)
    if _is_missing(payload.context.condition.oxygen_level):
        l002_text = _resolve_limitation_text(bundle, "L002", "Unknown oxygen level.")
        if l002_text not in limitations:
            limitations.append(l002_text)
    if any(status == ProgramStatus.NOT_MEASURED for status in program_statuses.values()):
        l004_text = _resolve_limitation_text(bundle, "L004", "Some expected markers are NOT_MEASURED.")
        if l004_text not in limitations:
            limitations.append(l004_text)
    if has_blocking_conflict:
        l003_text = _resolve_limitation_text(bundle, "L003", "Conflicting evidence across core programs.")
        if l003_text not in limitations:
            limitations.append(l003_text)
    missing_key_context_for_conditional = (
        payload.data_type is None
        or _is_missing(payload.context.condition.oxygen_level)
        or not timepoint_known
    )
    mode = _resolve_inference_mode(
        missing_mandatory=missing_mandatory,
        all_context_conflicts=all_context_conflicts,
        missing_key_context_for_conditional=missing_key_context_for_conditional,
        has_blocking_conflict=has_blocking_conflict,
        has_blocking_limitation=blocking_limitation,
        has_direct_evidence_support=has_direct_evidence_support,
        has_data_support_or_compat=has_data_support_or_compat,
        has_data_distinguishability=has_data_distinguishability,
        forced_target_mode=forced_target_mode,
    )

    return HypothesisEngineOutput(
        query_id=payload.query_id,
        scenario=payload.scenario,
        rule_set_version=_resolve_rule_set_version(bundle),
        rules_bundle_hash=compute_rules_bundle_hash(bundle),
        mode=mode,
        abstention_reason=None,
        missing_mandatory_fields=missing_mandatory,
        missing_context_fields=missing_context,
        context_conflicts=all_context_conflicts,
        program_statuses=program_statuses,
        hypotheses=evaluations,
        rule_conflicts=rule_conflicts,
        pairwise_relations=pairwise_relations,
        discriminating_measurements=measurements,
        limitations=limitations,
        model_prior_notes=list(payload.model_prior_notes),
        pilot_analysis=_build_pilot_analysis(_pilot_il1, _pilot_hyps),
    )
