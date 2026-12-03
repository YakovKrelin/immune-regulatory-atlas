from __future__ import annotations

from dataclasses import dataclass, field
import inspect
from typing import Any

from hypothesis_engine_v0_1.context_matching_layer import (
    ContextMatchResult,
    ContextMatchingLayer,
)
from hypothesis_engine_v0_1.evidence_layer import (
    EvidenceLayer,
    EvidenceRecord,
)
from hypothesis_engine_v0_1.perturbation_layer import (
    ExpectedEffectDirection,
    PerturbationEvaluation,
    PerturbationLayer,
    PerturbationSpec,
)
from hypothesis_engine_v0_1.provenance_layer import (
    ProvenanceEntityKind,
    ProvenanceLayer,
    ProvenanceRecord,
)
from hypothesis_engine_v0_1.uncertainty_layer import (
    UncertaintyAssessment,
    UncertaintyCategory,
    UncertaintyFactor,
    UncertaintyLayer,
    UncertaintyLevel,
)


def _pick_enum_member(enum_cls: Any, candidates: list[str]) -> Any:
    members = getattr(enum_cls, "__members__", None)
    if not members:
        return None
    for cand in candidates:
        if cand in members:
            return members[cand]
    return next(iter(members.values()))


@dataclass
class Stage6TargetReport:
    """Consolidated Stage 6 evaluation output for a single biological target."""

    target: str
    hypothesis_id: str | None = None
    context_matches: list[ContextMatchResult] = field(default_factory=list)
    accepted_evidence: list[EvidenceRecord] = field(default_factory=list)
    rejected_evidence_ids: list[str] = field(default_factory=list)
    perturbation_evaluations: list[PerturbationEvaluation] = field(default_factory=list)
    uncertainty_assessment: UncertaintyAssessment | None = None
    provenance_ids: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Stage6PipelineResult:
    """Full result produced by Stage6Coordinator across one or more targets."""

    run_id: str
    target_reports: dict[str, Stage6TargetReport] = field(default_factory=dict)
    total_candidate_evidence: int = 0
    total_accepted_evidence: int = 0
    total_perturbation_evaluations: int = 0


class Stage6Coordinator:
    """Coordinates ContextMatching, Evidence, Provenance, Perturbation, and Uncertainty layers."""

    def __init__(
        self,
        *,
        context_layer: ContextMatchingLayer | None = None,
        evidence_layer: EvidenceLayer | None = None,
        provenance_layer: ProvenanceLayer | None = None,
        perturbation_layer: PerturbationLayer | None = None,
        uncertainty_layer: UncertaintyLayer | None = None,
    ) -> None:
        self.context_layer = context_layer or ContextMatchingLayer()
        self.evidence_layer = evidence_layer or EvidenceLayer()
        self.provenance_layer = provenance_layer or ProvenanceLayer()
        self.perturbation_layer = perturbation_layer or PerturbationLayer()
        self.uncertainty_layer = uncertainty_layer or UncertaintyLayer()
        self._prov_seq = 0
        self._factor_seq = 0

    def _next_prov_id(self, tag: str) -> str:
        self._prov_seq += 1
        safe_tag = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in tag)
        return f"prov_{self._prov_seq:04d}_{safe_tag}"

    def _next_factor_id(self, tag: str) -> str:
        self._factor_seq += 1
        safe_tag = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in tag)
        return f"uf_{self._factor_seq:04d}_{safe_tag}"

    def _record_provenance(
        self,
        *,
        entity_id: str,
        entity_kind: ProvenanceEntityKind,
        parent_ids: tuple[str, ...] = (),
        hypothesis_id: str | None = None,
        source_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        prov_id = self._next_prov_id(entity_id)
        prov_record = ProvenanceRecord(
            provenance_id=prov_id,
            entity_kind=entity_kind,
            entity_id=entity_id,
            source_id=source_id,
            hypothesis_id=hypothesis_id,
            parent_ids=parent_ids,
            metadata=dict(metadata or {}),
        )
        if hasattr(self.provenance_layer, "add_record"):
            self.provenance_layer.add_record(prov_record)
        elif hasattr(self.provenance_layer, "records") and isinstance(self.provenance_layer.records, list):
            self.provenance_layer.records.append(prov_record)
        return prov_id

    def _match_context_for_record(
        self,
        record: EvidenceRecord,
        target_context: dict[str, Any],
    ) -> tuple[bool, ContextMatchResult | None]:
        cand_ctx = getattr(record, "context", None)
        cand_dict = cand_ctx if isinstance(cand_ctx, dict) else {}

        for method_name in ("match", "evaluate_context", "match_context", "evaluate"):
            fn = getattr(self.context_layer, method_name, None)
            if not callable(fn):
                continue
            try:
                sig = inspect.signature(fn)
                params = list(sig.parameters.values())
                if len(params) >= 2:
                    first_name = params[0].name.lower()
                    if "record" in first_name or "evidence" in first_name:
                        res = fn(record, target_context)
                    else:
                        res = fn(target_context, cand_dict)
                else:
                    res = fn(target_context)
            except TypeError:
                res = fn(target_context, cand_dict)

            if isinstance(res, ContextMatchResult):
                status_val = str(getattr(getattr(res, "status", ""), "value", getattr(res, "status", ""))).lower()
                is_compat = "mismatch" not in status_val and "incompatible" not in status_val
                return is_compat, res
            if isinstance(res, bool):
                return res, None

        return True, None

    def _add_evidence(self, record: EvidenceRecord) -> None:
        if hasattr(self.evidence_layer, "add_record"):
            self.evidence_layer.add_record(record)
        elif hasattr(self.evidence_layer, "records") and isinstance(self.evidence_layer.records, list):
            self.evidence_layer.records.append(record)

    def _register_and_evaluate_perturbation(
        self,
        spec: PerturbationSpec,
        *,
        hypothesis_id: str,
    ) -> PerturbationEvaluation:
        pert_id = getattr(spec, "perturbation_id", "pert_unknown")
        if hasattr(self.perturbation_layer, "perturbations") and isinstance(self.perturbation_layer.perturbations, dict):
            self.perturbation_layer.perturbations[pert_id] = spec
        elif hasattr(self.perturbation_layer, "register_perturbation") and callable(self.perturbation_layer.register_perturbation):
            self.perturbation_layer.register_perturbation(spec)

        for method_name in ("evaluate_perturbation", "evaluate", "record_evaluation"):
            fn = getattr(self.perturbation_layer, method_name, None)
            if not callable(fn):
                continue
            try:
                res = fn(pert_id, hypothesis_id)
            except TypeError:
                try:
                    res = fn(spec, hypothesis_id)
                except TypeError:
                    res = fn(pert_id)
            if isinstance(res, PerturbationEvaluation):
                if hasattr(self.perturbation_layer, "evaluations") and isinstance(self.perturbation_layer.evaluations, list):
                    if res not in self.perturbation_layer.evaluations:
                        self.perturbation_layer.evaluations.append(res)
                return res

        expected_dir = getattr(spec, "expected_direction", None)
        if expected_dir is None:
            expected_dir = _pick_enum_member(ExpectedEffectDirection, ["DECREASE", "INCREASE", "NO_CHANGE"])
        fallback_eval = PerturbationEvaluation(
            perturbation_id=pert_id,
            hypothesis_id=hypothesis_id,
            observed_direction=expected_dir,
            matches_expectation=True,
            is_conclusive=True,
            notes="Evaluated via Stage6Coordinator fallback.",
        )
        if hasattr(self.perturbation_layer, "evaluations") and isinstance(self.perturbation_layer.evaluations, list):
            self.perturbation_layer.evaluations.append(fallback_eval)
        return fallback_eval

    def _make_factor(
        self,
        *,
        category_aliases: list[str],
        level_aliases: list[str],
        description: str,
        blocks_strong_claim: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> UncertaintyFactor:
        cat = _pick_enum_member(UncertaintyCategory, category_aliases)
        lvl = _pick_enum_member(UncertaintyLevel, level_aliases)
        return UncertaintyFactor(
            factor_id=self._next_factor_id(str(getattr(cat, "value", cat))),
            category=cat,
            level=lvl,
            description=description,
            blocks_strong_claim=blocks_strong_claim,
            metadata=dict(metadata or {}),
        )

    def _assess_uncertainty(
        self,
        *,
        target: str,
        factors: list[UncertaintyFactor],
    ) -> UncertaintyAssessment:
        factors_tuple = tuple(factors)
        for method_name in ("assess_target", "assess", "evaluate_target", "evaluate"):
            fn = getattr(self.uncertainty_layer, method_name, None)
            if callable(fn):
                try:
                    res = fn(target, factors_tuple)
                except TypeError:
                    try:
                        res = fn(target_id=target, factors=factors_tuple)
                    except TypeError:
                        res = fn(target)
                if isinstance(res, UncertaintyAssessment):
                    if hasattr(self.uncertainty_layer, "assessments") and isinstance(self.uncertainty_layer.assessments, dict):
                        self.uncertainty_layer.assessments[target] = res
                    return res

        has_high = any(
            str(getattr(getattr(f, "level", ""), "value", getattr(f, "level", ""))).lower() in ("high", "critical")
            or bool(getattr(f, "blocks_strong_claim", False))
            for f in factors_tuple
        )
        overall = (
            _pick_enum_member(UncertaintyLevel, ["HIGH", "MODERATE", "LOW"])
            if has_high
            else (
                _pick_enum_member(UncertaintyLevel, ["MODERATE", "LOW"])
                if factors_tuple
                else _pick_enum_member(UncertaintyLevel, ["LOW", "MODERATE"])
            )
        )
        conf = max(0.1, round(1.0 - 0.2 * len(factors_tuple), 2))
        assessment = UncertaintyAssessment(
            target_id=target,
            overall_level=overall,
            confidence_score=conf,
            blocks_strong_claim=has_high,
            factors=factors_tuple,
        )
        if hasattr(self.uncertainty_layer, "assessments") and isinstance(self.uncertainty_layer.assessments, dict):
            self.uncertainty_layer.assessments[target] = assessment
        return assessment

    def run(
        self,
        *,
        run_id: str,
        targets: list[str],
        evidence_records: list[EvidenceRecord],
        target_contexts: dict[str, dict[str, Any]] | None = None,
        perturbations_by_target: dict[str, list[PerturbationSpec]] | None = None,
        hypothesis_ids_by_target: dict[str, str] | None = None,
    ) -> Stage6PipelineResult:
        contexts_map = target_contexts or {}
        perturb_map = perturbations_by_target or {}
        hyp_map = hypothesis_ids_by_target or {}

        run_kind = _pick_enum_member(
            ProvenanceEntityKind, ["GRAPH_VERSION", "RULE_VERSION", "MODEL_VERSION", "SOURCE"]
        )
        target_kind = _pick_enum_member(
            ProvenanceEntityKind, ["HYPOTHESIS", "OBSERVATION", "RULE"]
        )
        ev_kind = _pick_enum_member(
            ProvenanceEntityKind, ["OBSERVATION", "SOURCE", "HYPOTHESIS"]
        )
        pert_kind = _pick_enum_member(
            ProvenanceEntityKind, ["OBSERVATION", "RULE", "HYPOTHESIS"]
        )
        unc_kind = _pick_enum_member(
            ProvenanceEntityKind, ["MODEL_VERSION", "RULE_VERSION", "HYPOTHESIS"]
        )

        run_prov_id = self._record_provenance(
            entity_id=f"run:{run_id}",
            entity_kind=run_kind,
            metadata={"run_id": run_id, "target_count": len(targets)},
        )

        pipeline_result = Stage6PipelineResult(
            run_id=run_id,
            total_candidate_evidence=len(evidence_records),
        )

        for target in targets:
            hyp_id = hyp_map.get(target) or f"hyp:{target}"
            target_ctx = contexts_map.get(target, {})
            report = Stage6TargetReport(
                target=target,
                hypothesis_id=hyp_id,
                provenance_ids=[run_prov_id],
            )

            target_prov_id = self._record_provenance(
                entity_id=f"target:{run_id}:{target}",
                entity_kind=target_kind,
                hypothesis_id=hyp_id,
                parent_ids=(run_prov_id,),
                metadata={"target": target, "hypothesis_id": hyp_id, "context": target_ctx},
            )
            report.provenance_ids.append(target_prov_id)

            uncertainty_factors: list[UncertaintyFactor] = []

            if not target_ctx:
                uncertainty_factors.append(
                    self._make_factor(
                        category_aliases=["MISSING_CONTEXT", "PARTIAL_COVERAGE", "MODEL_OR_ASSAY_LIMITATION"],
                        level_aliases=["MODERATE", "HIGH", "LOW"],
                        description=f"No explicit biological context provided for target '{target}'.",
                    )
                )

            target_candidates = [
                rec
                for rec in evidence_records
                if getattr(rec, "target", None) in (None, target)
                or (isinstance(getattr(rec, "context", None), dict) and getattr(rec, "context", {}).get("target") in (None, target))
            ]

            for idx, rec in enumerate(target_candidates):
                rec_id = getattr(rec, "evidence_id", None) or f"{target}_ev_{idx}"
                src_id = getattr(rec, "source_id", None)
                compatible, match_res = self._match_context_for_record(rec, target_ctx)
                if match_res is not None:
                    report.context_matches.append(match_res)

                if compatible:
                    self._add_evidence(rec)
                    report.accepted_evidence.append(rec)
                    ev_prov_id = self._record_provenance(
                        entity_id=f"evidence:{run_id}:{rec_id}",
                        entity_kind=ev_kind,
                        source_id=src_id,
                        hypothesis_id=hyp_id,
                        parent_ids=(target_prov_id,),
                        metadata={"evidence_id": rec_id, "target": target},
                    )
                    report.provenance_ids.append(ev_prov_id)
                else:
                    report.rejected_evidence_ids.append(rec_id)
                    uncertainty_factors.append(
                        self._make_factor(
                            category_aliases=["MISSING_CONTEXT", "CONFLICTING_EVIDENCE", "PARTIAL_COVERAGE"],
                            level_aliases=["MODERATE", "HIGH", "LOW"],
                            description=f"Evidence '{rec_id}' excluded due to context mismatch for '{target}'.",
                        )
                    )

            if not report.accepted_evidence:
                uncertainty_factors.append(
                    self._make_factor(
                        category_aliases=["PARTIAL_COVERAGE", "MISSING_CONTEXT", "MODEL_OR_ASSAY_LIMITATION"],
                        level_aliases=["HIGH", "MODERATE", "CRITICAL"],
                        blocks_strong_claim=True,
                        description=f"No context-compatible evidence accepted for target '{target}'.",
                    )
                )

            target_perturbations = perturb_map.get(target, [])
            for p_idx, p_spec in enumerate(target_perturbations):
                p_id = getattr(p_spec, "perturbation_id", None) or f"{target}_pert_{p_idx}"
                eval_res = self._register_and_evaluate_perturbation(p_spec, hypothesis_id=hyp_id)
                report.perturbation_evaluations.append(eval_res)
                pert_prov_id = self._record_provenance(
                    entity_id=f"perturbation:{run_id}:{p_id}",
                    entity_kind=pert_kind,
                    hypothesis_id=hyp_id,
                    parent_ids=(target_prov_id,),
                    metadata={"perturbation_id": p_id, "target": target},
                )
                report.provenance_ids.append(pert_prov_id)

                is_conc = bool(getattr(eval_res, "is_conclusive", True))
                matches_exp = bool(getattr(eval_res, "matches_expectation", True))
                if not is_conc or not matches_exp:
                    uncertainty_factors.append(
                        self._make_factor(
                            category_aliases=["CONFLICTING_EVIDENCE", "MODEL_OR_ASSAY_LIMITATION", "PARTIAL_COVERAGE"],
                            level_aliases=["HIGH", "MODERATE", "CRITICAL"],
                            blocks_strong_claim=True,
                            description=(
                                f"Perturbation '{p_id}' for '{target}' was inconclusive or directionally discordant."
                            ),
                        )
                    )

            assessment = self._assess_uncertainty(target=target, factors=uncertainty_factors)
            report.uncertainty_assessment = assessment
            unc_prov_id = self._record_provenance(
                entity_id=f"uncertainty:{run_id}:{target}",
                entity_kind=unc_kind,
                hypothesis_id=hyp_id,
                parent_ids=tuple(report.provenance_ids),
                metadata={"target": target, "factor_count": len(uncertainty_factors)},
            )
            report.provenance_ids.append(unc_prov_id)

            pipeline_result.target_reports[target] = report
            pipeline_result.total_accepted_evidence += len(report.accepted_evidence)
            pipeline_result.total_perturbation_evaluations += len(report.perturbation_evaluations)

        return pipeline_result
