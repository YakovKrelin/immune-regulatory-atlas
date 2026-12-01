from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

import yaml

ALLOWED_DIRECTIONS = frozenset({"UP", "DOWN"})
ALLOWED_SEVERITIES = frozenset({"low", "moderate", "high"})
ALLOWED_MODES = frozenset({"conditional_inference", "weak_inference", "hard_abstention"})
ALLOWED_AGGREGATIONS = frozenset({"weighted_direction", "directional_majority"})
ALLOWED_CONFLICT_POLICIES = frozenset({"conflict", "mixed", "abstain", "ignore"})
ALLOWED_CONFLICT_KINDS = frozenset({"direct_program_conflict", "hypothesis_opposition", "partial_marker_conflict"})


class RulesValidationError(ValueError):
    """Raised when YAML rule files fail schema or cross-reference validation."""


def _freeze_mapping(data: Mapping[str, Any]) -> Mapping[str, Any]:
    frozen: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, Mapping):
            frozen[key] = _freeze_mapping(value)
        elif isinstance(value, list):
            frozen[key] = tuple(
                _freeze_mapping(item) if isinstance(item, Mapping) else item
                for item in value
            )
        else:
            frozen[key] = value
    return MappingProxyType(frozen)


def _require_mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise RulesValidationError(f"{label} must be a mapping.")
    return dict(value)


def _require_non_empty_str(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RulesValidationError(f"{label} must be a non-empty string.")
    return value.strip()


def _require_str_list(value: Any, label: str, allow_empty: bool = False) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise RulesValidationError(f"{label} must be a list of strings.")
    if not allow_empty and not value:
        raise RulesValidationError(f"{label} must not be empty.")
    items: list[str] = []
    for index, item in enumerate(value):
        items.append(_require_non_empty_str(item, f"{label}[{index}]"))
    return tuple(items)


def _require_number(value: Any, label: str, min_value: float | None = None, max_value: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RulesValidationError(f"{label} must be a number.")
    num = float(value)
    if min_value is not None and num < min_value:
        raise RulesValidationError(f"{label} ({num}) must be >= {min_value}.")
    if max_value is not None and num > max_value:
        raise RulesValidationError(f"{label} ({num}) must be <= {max_value}.")
    return num


@dataclass(frozen=True)
class RuleSpec:
    rule_id: str
    description: str
    when_all: tuple[Mapping[str, Any], ...]
    when_any: tuple[Mapping[str, Any], ...]
    when_missing_context: tuple[str, ...]
    when_conflict: bool
    supports_hypotheses: tuple[str, ...]
    attach_limitation: str | None
    rationale_template: str


@dataclass(frozen=True)
class HypothesisSpec:
    hypothesis_id: str
    title: str
    supporting_rules: tuple[str, ...]
    programs: tuple[str, ...]
    conflicting_hypotheses: tuple[str, ...]
    default_rationale: str


@dataclass(frozen=True)
class MarkerSpec:
    name: str
    expected_direction: str
    weight: float


@dataclass(frozen=True)
class ProgramSpec:
    program_id: str
    title: str
    aggregation: str
    min_active_markers: int
    allow_partial: bool
    on_conflict: str
    markers: tuple[MarkerSpec, ...]


@dataclass(frozen=True)
class ConflictSpec:
    conflict_id: str
    kind: str
    blocks_conditional_inference: bool
    target_mode: str
    rationale: str
    raw: Mapping[str, Any]


@dataclass(frozen=True)
class LimitationSpec:
    limitation_id: str
    code: str
    text: str
    affects_mode: bool
    blocks_conditional_inference: bool
    severity: str
    target_mode: str | None


@dataclass(frozen=True)
class ContextDimensionSpec:
    dimension: str
    allowed_values: tuple[str, ...]
    missing_values: tuple[str | None, ...]
    required_for_strong_inference: bool


@dataclass(frozen=True)
class MeasurementCatalogSpec:
    allowed_statuses: tuple[str, ...]
    context_dimensions: Mapping[str, ContextDimensionSpec]
    markers: Mapping[str, Mapping[str, Any]]


@dataclass(frozen=True)
class ScoringPolicySpec:
    source_weights: Mapping[str, float]
    default_source_weight: float
    conflict_penalty_factor: float
    min_support_threshold: float


@dataclass(frozen=True)
class LoadedRulesBundle:
    schema_version: int
    model_id: str
    title: str
    required_context_fields: tuple[str, ...]
    optional_context_fields: tuple[str, ...]
    thresholds: Mapping[str, float]
    scoring_policy: ScoringPolicySpec
    inference_modes: Mapping[str, str]
    rules: Mapping[str, RuleSpec]
    hypotheses: Mapping[str, HypothesisSpec]
    programs: Mapping[str, ProgramSpec]
    conflicts: Mapping[str, ConflictSpec]
    limitations: Mapping[str, LimitationSpec]
    measurements: MeasurementCatalogSpec


def _load_yaml_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise RulesValidationError(f"Required rule file not found: {path}")
    try:
        content = path.read_text(encoding="utf-8")
        data = yaml.safe_load(content)
    except yaml.YAMLError as exc:
        raise RulesValidationError(f"Invalid YAML syntax in {path.name}: {exc}") from exc
    return _require_mapping(data, f"Top-level content of {path.name}")


def _validate_schema_version(data: Mapping[str, Any], filename: str, expected: int = 1) -> int:
    version = data.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int) or version != expected:
        raise RulesValidationError(f"{filename}: schema_version must be {expected}.")
    return version


def load_rules_bundle(rules_dir: str | Path) -> LoadedRulesBundle:
    base_path = Path(rules_dir)
    if not base_path.is_dir():
        raise RulesValidationError(f"Rules directory does not exist: {base_path}")

    model_raw = _load_yaml_file(base_path / "il6_hypoxia_macrophage.yaml")
    hypotheses_raw = _load_yaml_file(base_path / "hypotheses.yaml")
    programs_raw = _load_yaml_file(base_path / "programs.yaml")
    conflicts_raw = _load_yaml_file(base_path / "conflicts.yaml")
    limitations_raw = _load_yaml_file(base_path / "limitations.yaml")
    measurements_raw = _load_yaml_file(base_path / "measurements.yaml")

    schema_version = _validate_schema_version(model_raw, "il6_hypoxia_macrophage.yaml")
    _validate_schema_version(hypotheses_raw, "hypotheses.yaml")
    _validate_schema_version(programs_raw, "programs.yaml")
    _validate_schema_version(conflicts_raw, "conflicts.yaml")
    _validate_schema_version(limitations_raw, "limitations.yaml")
    _validate_schema_version(measurements_raw, "measurements.yaml")

    allowed_statuses = _require_str_list(measurements_raw.get("allowed_statuses"), "measurements.allowed_statuses")
    allowed_status_set = frozenset(allowed_statuses)

    ctx_dims_raw = _require_mapping(measurements_raw.get("context_dimensions"), "measurements.context_dimensions")
    context_dimensions: dict[str, ContextDimensionSpec] = {}
    for dim_name, dim_cfg_raw in ctx_dims_raw.items():
        dim_key = _require_non_empty_str(dim_name, "context_dimensions key")
        dim_cfg = _require_mapping(dim_cfg_raw, f"context_dimensions.{dim_key}")
        allowed_vals = _require_str_list(dim_cfg.get("allowed_values"), f"context_dimensions.{dim_key}.allowed_values")
        raw_missing = dim_cfg.get("missing_values")
        if not isinstance(raw_missing, list):
            raise RulesValidationError(f"context_dimensions.{dim_key}.missing_values must be a list.")
        missing_vals: list[str | None] = []
        for idx, m_val in enumerate(raw_missing):
            if m_val is None:
                missing_vals.append(None)
            elif isinstance(m_val, str):
                missing_vals.append(m_val)
            else:
                raise RulesValidationError(
                    f"context_dimensions.{dim_key}.missing_values[{idx}] must be string or null."
                )
        req_strong = dim_cfg.get("required_for_strong_inference")
        if not isinstance(req_strong, bool):
            raise RulesValidationError(
                f"context_dimensions.{dim_key}.required_for_strong_inference must be a boolean."
            )
        context_dimensions[dim_key] = ContextDimensionSpec(
            dimension=dim_key,
            allowed_values=allowed_vals,
            missing_values=tuple(missing_vals),
            required_for_strong_inference=req_strong,
        )

    markers_catalog_raw = _require_mapping(measurements_raw.get("markers"), "measurements.markers")
    markers_catalog: dict[str, Mapping[str, Any]] = {}
    for m_name, m_cfg_raw in markers_catalog_raw.items():
        m_key = _require_non_empty_str(m_name, "measurements.markers key")
        m_cfg = _require_mapping(m_cfg_raw, f"measurements.markers.{m_key}")
        unit = _require_non_empty_str(m_cfg.get("unit"), f"measurements.markers.{m_key}.unit")
        default_status = _require_non_empty_str(
            m_cfg.get("default_missing_status"),
            f"measurements.markers.{m_key}.default_missing_status",
        )
        if default_status not in allowed_status_set:
            raise RulesValidationError(
                f"measurements.markers.{m_key}.default_missing_status '{default_status}' not in allowed_statuses."
            )
        markers_catalog[m_key] = _freeze_mapping({"unit": unit, "default_missing_status": default_status})

    measurements_spec = MeasurementCatalogSpec(
        allowed_statuses=allowed_statuses,
        context_dimensions=MappingProxyType(context_dimensions),
        markers=MappingProxyType(markers_catalog),
    )

    programs_raw_map = _require_mapping(programs_raw.get("programs"), "programs.programs")
    programs: dict[str, ProgramSpec] = {}
    for prog_id_raw, prog_cfg_raw in programs_raw_map.items():
        prog_id = _require_non_empty_str(prog_id_raw, "programs key")
        prog_cfg = _require_mapping(prog_cfg_raw, f"programs.{prog_id}")
        title = _require_non_empty_str(prog_cfg.get("title"), f"programs.{prog_id}.title")
        aggregation = _require_non_empty_str(prog_cfg.get("aggregation"), f"programs.{prog_id}.aggregation")
        if aggregation not in ALLOWED_AGGREGATIONS:
            raise RulesValidationError(f"programs.{prog_id}.aggregation '{aggregation}' is not supported.")

        min_active = prog_cfg.get("min_active_markers")
        if isinstance(min_active, bool) or not isinstance(min_active, int) or min_active < 1:
            raise RulesValidationError(f"programs.{prog_id}.min_active_markers must be an integer >= 1.")

        allow_partial = prog_cfg.get("allow_partial")
        if not isinstance(allow_partial, bool):
            raise RulesValidationError(f"programs.{prog_id}.allow_partial must be a boolean.")

        on_conflict = _require_non_empty_str(prog_cfg.get("on_conflict"), f"programs.{prog_id}.on_conflict")
        if on_conflict not in ALLOWED_CONFLICT_POLICIES:
            raise RulesValidationError(f"programs.{prog_id}.on_conflict '{on_conflict}' is not supported.")

        markers_list_raw = prog_cfg.get("markers")
        if not isinstance(markers_list_raw, list) or not markers_list_raw:
            raise RulesValidationError(f"programs.{prog_id}.markers must be a non-empty list.")

        seen_prog_markers: set[str] = set()
        program_markers: list[MarkerSpec] = []
        for idx, m_item_raw in enumerate(markers_list_raw):
            m_item = _require_mapping(m_item_raw, f"programs.{prog_id}.markers[{idx}]")
            m_name = _require_non_empty_str(m_item.get("name"), f"programs.{prog_id}.markers[{idx}].name")
            if m_name not in markers_catalog:
                raise RulesValidationError(
                    f"programs.{prog_id}.markers[{idx}].name '{m_name}' is not defined in measurements.yaml."
                )
            if m_name in seen_prog_markers:
                raise RulesValidationError(f"Duplicate marker '{m_name}' in program '{prog_id}'.")
            seen_prog_markers.add(m_name)

            expected_dir = _require_non_empty_str(
                m_item.get("expected_direction"),
                f"programs.{prog_id}.markers[{idx}].expected_direction",
            )
            if expected_dir not in ALLOWED_DIRECTIONS:
                raise RulesValidationError(
                    f"programs.{prog_id}.markers[{idx}].expected_direction '{expected_dir}' must be UP or DOWN."
                )
            weight = _require_number(
                m_item.get("weight"),
                f"programs.{prog_id}.markers[{idx}].weight",
                min_value=0.0,
            )
            program_markers.append(
                MarkerSpec(name=m_name, expected_direction=expected_dir, weight=weight)
            )

        programs[prog_id] = ProgramSpec(
            program_id=prog_id,
            title=title,
            aggregation=aggregation,
            min_active_markers=min_active,
            allow_partial=allow_partial,
            on_conflict=on_conflict,
            markers=tuple(program_markers),
        )

    limitations_list_raw = limitations_raw.get("limitations")
    if not isinstance(limitations_list_raw, list) or not limitations_list_raw:
        raise RulesValidationError("limitations.limitations must be a non-empty list.")

    limitations: dict[str, LimitationSpec] = {}
    for idx, lim_raw in enumerate(limitations_list_raw):
        lim = _require_mapping(lim_raw, f"limitations[{idx}]")
        lim_id = _require_non_empty_str(lim.get("limitation_id"), f"limitations[{idx}].limitation_id")
        if lim_id in limitations:
            raise RulesValidationError(f"Duplicate limitation_id '{lim_id}'.")
        code = _require_non_empty_str(lim.get("code"), f"limitations[{idx}].code")
        text = _require_non_empty_str(lim.get("text"), f"limitations[{idx}].text")
        affects_mode = lim.get("affects_mode")
        if not isinstance(affects_mode, bool):
            raise RulesValidationError(f"limitations[{idx}].affects_mode must be a boolean.")
        blocks_cond = lim.get("blocks_conditional_inference")
        if not isinstance(blocks_cond, bool):
            raise RulesValidationError(f"limitations[{idx}].blocks_conditional_inference must be a boolean.")
        severity = _require_non_empty_str(lim.get("severity"), f"limitations[{idx}].severity")
        if severity not in ALLOWED_SEVERITIES:
            raise RulesValidationError(f"limitations[{idx}].severity '{severity}' is invalid.")
        target_mode_raw = lim.get("target_mode")
        target_mode: str | None
        if target_mode_raw is None:
            target_mode = None
        else:
            target_mode = _require_non_empty_str(target_mode_raw, f"limitations[{idx}].target_mode")
            if target_mode not in ALLOWED_MODES:
                raise RulesValidationError(f"limitations[{idx}].target_mode '{target_mode}' is invalid.")
        if affects_mode and target_mode is None:
            raise RulesValidationError(
                f"Limitation '{lim_id}' has affects_mode=true but target_mode is null."
            )

        limitations[lim_id] = LimitationSpec(
            limitation_id=lim_id,
            code=code,
            text=text,
            affects_mode=affects_mode,
            blocks_conditional_inference=blocks_cond,
            severity=severity,
            target_mode=target_mode,
        )

    model_id = _require_non_empty_str(model_raw.get("model_id"), "model.model_id")
    model_title = _require_non_empty_str(model_raw.get("title"), "model.title")

    ctx_cfg = _require_mapping(model_raw.get("context"), "model.context")
    required_ctx = _require_str_list(ctx_cfg.get("required_fields"), "model.context.required_fields")
    optional_ctx = _require_str_list(ctx_cfg.get("optional_fields"), "model.context.optional_fields", allow_empty=True)
    for field_name in required_ctx:
        if field_name not in context_dimensions:
            raise RulesValidationError(
                f"model.context.required_fields entry '{field_name}' is not in measurements.context_dimensions."
            )

    thresholds_raw = _require_mapping(model_raw.get("thresholds"), "model.thresholds")
    thresholds: dict[str, float] = {}
    for t_key, t_val in thresholds_raw.items():
        key_str = _require_non_empty_str(t_key, "model.thresholds key")
        thresholds[key_str] = _require_number(t_val, f"model.thresholds.{key_str}", min_value=0.0, max_value=1.0)

    modes_raw = _require_mapping(model_raw.get("inference_modes"), "model.inference_modes")
    inference_modes: dict[str, str] = {}
    for mode_key, mode_val in modes_raw.items():
        key_str = _require_non_empty_str(mode_key, "model.inference_modes key")
        val_str = _require_non_empty_str(mode_val, f"model.inference_modes.{key_str}")
        if val_str not in ALLOWED_MODES:
            raise RulesValidationError(f"model.inference_modes.{key_str} '{val_str}' is invalid.")
        inference_modes[key_str] = val_str

    rules_list_raw = model_raw.get("rules")
    if not isinstance(rules_list_raw, list) or not rules_list_raw:
        raise RulesValidationError("model.rules must be a non-empty list.")

    rules: dict[str, RuleSpec] = {}
    for idx, r_raw in enumerate(rules_list_raw):
        r_map = _require_mapping(r_raw, f"model.rules[{idx}]")
        rule_id = _require_non_empty_str(r_map.get("id"), f"model.rules[{idx}].id")
        if rule_id in rules:
            raise RulesValidationError(f"Duplicate rule id '{rule_id}'.")
        description = _require_non_empty_str(r_map.get("description"), f"model.rules[{idx}].description")
        rationale_template = _require_non_empty_str(
            r_map.get("rationale_template"),
            f"model.rules[{idx}].rationale_template",
        )

        def _parse_program_conds(field: str) -> tuple[Mapping[str, Any], ...]:
            raw_conds = r_map.get(field)
            if raw_conds is None:
                return ()
            if not isinstance(raw_conds, list):
                raise RulesValidationError(f"model.rules[{idx}].{field} must be a list.")
            parsed: list[Mapping[str, Any]] = []
            for c_idx, c_item_raw in enumerate(raw_conds):
                c_item = _require_mapping(c_item_raw, f"model.rules[{idx}].{field}[{c_idx}]")
                prog_ref = _require_non_empty_str(
                    c_item.get("program"),
                    f"model.rules[{idx}].{field}[{c_idx}].program",
                )
                if prog_ref not in programs:
                    raise RulesValidationError(
                        f"Rule '{rule_id}' references unknown program '{prog_ref}'."
                    )
                direction = _require_non_empty_str(
                    c_item.get("direction"),
                    f"model.rules[{idx}].{field}[{c_idx}].direction",
                )
                if direction not in ALLOWED_DIRECTIONS:
                    raise RulesValidationError(
                        f"Rule '{rule_id}' has invalid direction '{direction}'."
                    )
                parsed.append(_freeze_mapping({"program": prog_ref, "direction": direction}))
            return tuple(parsed)

        when_all = _parse_program_conds("when_all")
        when_any = _parse_program_conds("when_any")

        missing_ctx_raw = r_map.get("when_missing_context")
        when_missing_context = (
            _require_str_list(missing_ctx_raw, f"model.rules[{idx}].when_missing_context")
            if missing_ctx_raw is not None
            else ()
        )
        for ctx_field in when_missing_context:
            if ctx_field not in context_dimensions:
                raise RulesValidationError(
                    f"Rule '{rule_id}' references unknown context field '{ctx_field}'."
                )

        when_conflict_raw = r_map.get("when_conflict", False)
        if not isinstance(when_conflict_raw, bool):
            raise RulesValidationError(f"model.rules[{idx}].when_conflict must be a boolean.")

        supports_hyp_raw = r_map.get("supports_hypotheses")
        supports_hypotheses = (
            _require_str_list(supports_hyp_raw, f"model.rules[{idx}].supports_hypotheses")
            if supports_hyp_raw is not None
            else ()
        )

        lim_ref_raw = r_map.get("attach_limitation")
        attach_limitation: str | None
        if lim_ref_raw is None:
            attach_limitation = None
        else:
            attach_limitation = _require_non_empty_str(lim_ref_raw, f"model.rules[{idx}].attach_limitation")
            if attach_limitation not in limitations:
                raise RulesValidationError(
                    f"Rule '{rule_id}' references unknown limitation '{attach_limitation}'."
                )

        rules[rule_id] = RuleSpec(
            rule_id=rule_id,
            description=description,
            when_all=when_all,
            when_any=when_any,
            when_missing_context=when_missing_context,
            when_conflict=when_conflict_raw,
            supports_hypotheses=supports_hyp_raw and supports_hypotheses or (),
            attach_limitation=attach_limitation,
            rationale_template=rationale_template,
        )

    hyp_list_raw = hypotheses_raw.get("hypotheses")
    if not isinstance(hyp_list_raw, list) or not hyp_list_raw:
        raise RulesValidationError("hypotheses.hypotheses must be a non-empty list.")

    hypotheses: dict[str, HypothesisSpec] = {}
    for idx, h_raw in enumerate(hyp_list_raw):
        h_map = _require_mapping(h_raw, f"hypotheses[{idx}]")
        hyp_id = _require_non_empty_str(h_map.get("id"), f"hypotheses[{idx}].id")
        if hyp_id in hypotheses:
            raise RulesValidationError(f"Duplicate hypothesis id '{hyp_id}'.")
        title = _require_non_empty_str(h_map.get("title"), f"hypotheses[{idx}].title")
        default_rationale = _require_non_empty_str(
            h_map.get("default_rationale"),
            f"hypotheses[{idx}].default_rationale",
        )

        sup_rules_raw = h_map.get("supporting_rules")
        supporting_rules = (
            _require_str_list(sup_rules_raw, f"hypotheses[{idx}].supporting_rules", allow_empty=True)
            if sup_rules_raw is not None
            else ()
        )
        for r_ref in supporting_rules:
            if r_ref not in rules:
                raise RulesValidationError(
                    f"Hypothesis '{hyp_id}' references unknown supporting rule '{r_ref}'."
                )

        progs_raw = h_map.get("programs")
        hyp_programs = (
            _require_str_list(progs_raw, f"hypotheses[{idx}].programs", allow_empty=True)
            if progs_raw is not None
            else ()
        )
        for p_ref in hyp_programs:
            if p_ref not in programs:
                raise RulesValidationError(
                    f"Hypothesis '{hyp_id}' references unknown program '{p_ref}'."
                )

        conf_hyp_raw = h_map.get("conflicting_hypotheses")
        conflicting_hypotheses = (
            _require_str_list(conf_hyp_raw, f"hypotheses[{idx}].conflicting_hypotheses", allow_empty=True)
            if conf_hyp_raw is not None
            else ()
        )

        hypotheses[hyp_id] = HypothesisSpec(
            hypothesis_id=hyp_id,
            title=title,
            supporting_rules=supporting_rules,
            programs=hyp_programs,
            conflicting_hypotheses=conflicting_hypotheses,
            default_rationale=default_rationale,
        )

    for rule in rules.values():
        for h_ref in rule.supports_hypotheses:
            if h_ref not in hypotheses:
                raise RulesValidationError(
                    f"Rule '{rule.rule_id}' supports unknown hypothesis '{h_ref}'."
                )

    for hyp in hypotheses.values():
        for other_h_ref in hyp.conflicting_hypotheses:
            if other_h_ref not in hypotheses:
                raise RulesValidationError(
                    f"Hypothesis '{hyp.hypothesis_id}' conflicts with unknown hypothesis '{other_h_ref}'."
                )

    conflicts_list_raw = conflicts_raw.get("conflicts")
    if not isinstance(conflicts_list_raw, list):
        raise RulesValidationError("conflicts.conflicts must be a list.")

    conflicts: dict[str, ConflictSpec] = {}
    for idx, c_raw in enumerate(conflicts_list_raw):
        c_map = _require_mapping(c_raw, f"conflicts[{idx}]")
        c_id = _require_non_empty_str(c_map.get("id"), f"conflicts[{idx}].id")
        if c_id in conflicts:
            raise RulesValidationError(f"Duplicate conflict id '{c_id}'.")
        kind = _require_non_empty_str(c_map.get("kind"), f"conflicts[{idx}].kind")
        if kind not in ALLOWED_CONFLICT_KINDS:
            raise RulesValidationError(f"conflicts[{idx}].kind '{kind}' is not supported.")

        blocks_cond = c_map.get("blocks_conditional_inference")
        if not isinstance(blocks_cond, bool):
            raise RulesValidationError(f"conflicts[{idx}].blocks_conditional_inference must be a boolean.")

        target_mode = _require_non_empty_str(c_map.get("target_mode"), f"conflicts[{idx}].target_mode")
        if target_mode not in ALLOWED_MODES:
            raise RulesValidationError(f"conflicts[{idx}].target_mode '{target_mode}' is invalid.")

        rationale = _require_non_empty_str(c_map.get("rationale"), f"conflicts[{idx}].rationale")

        for side_name in ("left", "right"):
            side_raw = c_map.get(side_name)
            if side_raw is None:
                continue
            side_map = _require_mapping(side_raw, f"conflicts[{idx}].{side_name}")
            if "program" in side_map:
                p_ref = _require_non_empty_str(side_map["program"], f"conflicts[{idx}].{side_name}.program")
                if p_ref not in programs:
                    raise RulesValidationError(
                        f"Conflict '{c_id}' references unknown program '{p_ref}' in {side_name}."
                    )
            if "hypothesis" in side_map:
                h_ref = _require_non_empty_str(side_map["hypothesis"], f"conflicts[{idx}].{side_name}.hypothesis")
                if h_ref not in hypotheses:
                    raise RulesValidationError(
                        f"Conflict '{c_id}' references unknown hypothesis '{h_ref}' in {side_name}."
                    )

        conflicts[c_id] = ConflictSpec(
            conflict_id=c_id,
            kind=kind,
            blocks_conditional_inference=blocks_cond,
            target_mode=target_mode,
            rationale=rationale,
            raw=_freeze_mapping(c_map),
        )

    scoring_policy_raw = _require_mapping(model_raw.get("scoring_policy"), "model.scoring_policy")
    default_source_weight = _require_number(
        scoring_policy_raw.get("default_source_weight"),
        "model.scoring_policy.default_source_weight",
        min_value=0.0,
    )
    conflict_penalty_factor = _require_number(
        scoring_policy_raw.get("conflict_penalty_factor"),
        "model.scoring_policy.conflict_penalty_factor",
        min_value=0.0,
        max_value=1.0,
    )
    min_support_threshold = _require_number(
        scoring_policy_raw.get("min_support_threshold"),
        "model.scoring_policy.min_support_threshold",
        min_value=0.0,
        max_value=1.0,
    )
    raw_weights_map = _require_mapping(
        scoring_policy_raw.get("source_weights", {}),
        "model.scoring_policy.source_weights",
    )
    source_weights: dict[str, float] = {}
    for w_key, w_val in raw_weights_map.items():
        w_name = _require_non_empty_str(w_key, "model.scoring_policy.source_weights key")
        source_weights[w_name] = _require_number(
            w_val,
            f"model.scoring_policy.source_weights.{w_name}",
            min_value=0.0,
        )
    scoring_policy = ScoringPolicySpec(
        source_weights=MappingProxyType(source_weights),
        default_source_weight=default_source_weight,
        conflict_penalty_factor=conflict_penalty_factor,
        min_support_threshold=min_support_threshold,
    )

    return LoadedRulesBundle(
        schema_version=schema_version,
        model_id=model_id,
        title=model_title,
        required_context_fields=required_ctx,
        optional_context_fields=optional_ctx,
        thresholds=MappingProxyType(thresholds),
        scoring_policy=scoring_policy,
        inference_modes=MappingProxyType(inference_modes),
        rules=MappingProxyType(rules),
        hypotheses=MappingProxyType(hypotheses),
        programs=MappingProxyType(programs),
        conflicts=MappingProxyType(conflicts),
        limitations=MappingProxyType(limitations),
        measurements=measurements_spec,
    )
