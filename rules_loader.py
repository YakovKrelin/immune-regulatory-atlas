from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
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
class DiscriminatingMeasurementSpec:
    measurement_id: str
    measurement: str
    recommended_assays: tuple[str, ...]
    discriminates: tuple[str, ...]
    rationale: str
    always: bool = False
    when_bulk_and_composition_unknown_or_changed: bool = False
    when_program_not_up: str | None = None
    when_nfkb_not_both_up: bool = False


@dataclass(frozen=True)
class DecisionStatusPolicySpec:
    non_separable_pair: tuple[str, str] = ("H1", "H2")
    non_separable_status: str = "NON_EXCLUSIVE_NOT_SEPARABLE"
    composition_shift_hypothesis: str = "H4"
    composition_shift_status: str = "WEAKLY_SUPPORTED"
    supported_or_compatible_status: str = "WEAKLY_SUPPORTED"
    hard_abstention_limitation: str = "Hard abstention triggered; hypothesis evaluation was not performed."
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
class OxygenThresholdsSpec:
    detector_low_pct_max: float = 5.0
    detector_low_condition_token: str = "normox"
    detector_high_pct_min: float = 18.0
    detector_high_condition_token: str = "hypox"
    engine_hypoxia_condition_token: str = "hypoxia"
    engine_hypoxia_pct_min: float = 10.0
    engine_normoxia_condition_token: str = "normoxia"
    engine_normoxia_pct_max: float = 5.0


@dataclass(frozen=True)
class NegativeEvidenceTokensSpec:
    retracted: tuple[str, ...] = ("retract",)
    no_effect: tuple[str, ...] = ("no effect", "null effect")
    not_replicated: tuple[str, ...] = ("not replicated", "failed to replicate")
    refuted: tuple[str, ...] = ("refut", "contradict")


@dataclass(frozen=True)
class ScoringPolicySpec:
    source_weights: Mapping[str, float]
    default_source_weight: float
    conflict_penalty_factor: float
    min_support_threshold: float


@dataclass(frozen=True)
class GovernanceSpec:
    rule_set_id: str
    version: str
    status: str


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
    oxygen_thresholds: OxygenThresholdsSpec = OxygenThresholdsSpec()
    target_mode_precedence: tuple[str, ...] = ("hard_abstention", "weak_inference")
    status_precedence: Mapping[str, int] = field(
        default_factory=lambda: {
            "contradicted": 5,
            "not_supported_by_data": 4,
            "supported": 3,
            "compatible": 2,
            "not_assessed": 1,
        }
    )
    negative_evidence_tokens: NegativeEvidenceTokensSpec = NegativeEvidenceTokensSpec()
    governance: GovernanceSpec = GovernanceSpec(
        rule_set_id="il6_hypoxia_macrophage_rules",
        version="0.1.0",
        status="active",
    )
    discriminating_measurements: tuple[DiscriminatingMeasurementSpec, ...] = ()
    decision_status_policy: DecisionStatusPolicySpec = field(default_factory=DecisionStatusPolicySpec)


def _load_yaml_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise RulesValidationError(f"Required rule file not found: {path}")
    try:
        content = path.read_text(encoding="utf-8")
        data = yaml.safe_load(content)
    except yaml.YAMLError as exc:
        raise RulesValidationError(f"Invalid YAML syntax in {path.name}: {exc}") from exc
    return _require_mapping(data, f"Top-level content of {path.name}")


def _reject_unknown_keys(
    mapping: Mapping[str, Any],
    allowed_keys: set[str] | frozenset[str],
    context_label: str,
) -> None:
    unknown = sorted(str(k) for k in mapping.keys() if k not in allowed_keys)
    if unknown:
        raise RulesValidationError(f"{context_label} contains unknown key(s): {', '.join(unknown)}.")


def _validate_schema_version(data: Mapping[str, Any], filename: str, expected: int = 1) -> int:
    version = data.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int) or version != expected:
        raise RulesValidationError(f"{filename}: schema_version must be {expected}.")
    return version



def _parse_oxygen_thresholds(raw_val: Any) -> OxygenThresholdsSpec:
    if raw_val is None:
        return OxygenThresholdsSpec()
    cfg = _require_mapping(raw_val, "measurements.oxygen_thresholds")
    spec = OxygenThresholdsSpec(
        detector_low_pct_max=_require_number(
            cfg.get("detector_low_pct_max", 5.0),
            "measurements.oxygen_thresholds.detector_low_pct_max",
            min_value=0.0,
        ),
        detector_low_condition_token=_require_non_empty_str(
            cfg.get("detector_low_condition_token", "normox"),
            "measurements.oxygen_thresholds.detector_low_condition_token",
        ).strip().lower(),
        detector_high_pct_min=_require_number(
            cfg.get("detector_high_pct_min", 18.0),
            "measurements.oxygen_thresholds.detector_high_pct_min",
            min_value=0.0,
        ),
        detector_high_condition_token=_require_non_empty_str(
            cfg.get("detector_high_condition_token", "hypox"),
            "measurements.oxygen_thresholds.detector_high_condition_token",
        ).strip().lower(),
        engine_hypoxia_condition_token=_require_non_empty_str(
            cfg.get("engine_hypoxia_condition_token", "hypoxia"),
            "measurements.oxygen_thresholds.engine_hypoxia_condition_token",
        ).strip().lower(),
        engine_hypoxia_pct_min=_require_number(
            cfg.get("engine_hypoxia_pct_min", 10.0),
            "measurements.oxygen_thresholds.engine_hypoxia_pct_min",
            min_value=0.0,
        ),
        engine_normoxia_condition_token=_require_non_empty_str(
            cfg.get("engine_normoxia_condition_token", "normoxia"),
            "measurements.oxygen_thresholds.engine_normoxia_condition_token",
        ).strip().lower(),
        engine_normoxia_pct_max=_require_number(
            cfg.get("engine_normoxia_pct_max", 5.0),
            "measurements.oxygen_thresholds.engine_normoxia_pct_max",
            min_value=0.0,
        ),
    )
    if spec.detector_low_pct_max >= spec.detector_high_pct_min:
        raise RulesValidationError(
            "measurements.oxygen_thresholds.detector_low_pct_max must be less than detector_high_pct_min."
        )
    if spec.engine_normoxia_pct_max >= spec.engine_hypoxia_pct_min:
        raise RulesValidationError(
            "measurements.oxygen_thresholds.engine_normoxia_pct_max must be less than engine_hypoxia_pct_min."
        )
    return spec


def _normalize_token_tuple(raw_items: Any, field_name: str, seen: set[str]) -> tuple[str, ...]:
    normalized: list[str] = []
    for item in _require_str_list(raw_items, field_name):
        tok = item.strip().lower()
        if not tok:
            raise RulesValidationError(f"{field_name} cannot contain blank or whitespace-only tokens.")
        if tok in seen:
            raise RulesValidationError(f"Duplicate negative evidence token '{tok}' in {field_name}.")
        seen.add(tok)
        normalized.append(tok)
    return tuple(normalized)


def _parse_negative_evidence_tokens(raw_val: Any) -> NegativeEvidenceTokensSpec:
    if raw_val is None:
        return NegativeEvidenceTokensSpec()
    cfg = _require_mapping(raw_val, "conflicts.negative_evidence_tokens")
    seen: set[str] = set()
    return NegativeEvidenceTokensSpec(
        retracted=_normalize_token_tuple(
            cfg.get("retracted", ["retract"]),
            "conflicts.negative_evidence_tokens.retracted",
            seen,
        ),
        no_effect=_normalize_token_tuple(
            cfg.get("no_effect", ["no effect", "null effect"]),
            "conflicts.negative_evidence_tokens.no_effect",
            seen,
        ),
        not_replicated=_normalize_token_tuple(
            cfg.get("not_replicated", ["not replicated", "failed to replicate"]),
            "conflicts.negative_evidence_tokens.not_replicated",
            seen,
        ),
        refuted=_normalize_token_tuple(
            cfg.get("refuted", ["refut", "contradict"]),
            "conflicts.negative_evidence_tokens.refuted",
            seen,
        ),
    )


def compute_rules_bundle_hash(bundle: LoadedRulesBundle) -> str:
    canonical_payload = {
        "schema_version": bundle.schema_version,
        "model_id": bundle.model_id,
        "title": bundle.title,
        "required_context_fields": list(bundle.required_context_fields),
        "optional_context_fields": list(bundle.optional_context_fields),
        "thresholds": dict(sorted(bundle.thresholds.items())),
        "scoring_policy": {
            "source_weights": {
                k: bundle.scoring_policy.source_weights[k]
                for k in sorted(bundle.scoring_policy.source_weights.keys())
            },
            "default_source_weight": bundle.scoring_policy.default_source_weight,
            "conflict_penalty_factor": bundle.scoring_policy.conflict_penalty_factor,
            "min_support_threshold": bundle.scoring_policy.min_support_threshold,
        },
        "governance": {
            "rule_set_id": bundle.governance.rule_set_id,
            "version": bundle.governance.version,
            "status": bundle.governance.status,
        },
        "oxygen_thresholds": {
            "detector_low_pct_max": bundle.oxygen_thresholds.detector_low_pct_max,
            "detector_low_condition_token": bundle.oxygen_thresholds.detector_low_condition_token,
            "detector_high_pct_min": bundle.oxygen_thresholds.detector_high_pct_min,
            "detector_high_condition_token": bundle.oxygen_thresholds.detector_high_condition_token,
            "engine_hypoxia_condition_token": bundle.oxygen_thresholds.engine_hypoxia_condition_token,
            "engine_hypoxia_pct_min": bundle.oxygen_thresholds.engine_hypoxia_pct_min,
            "engine_normoxia_condition_token": bundle.oxygen_thresholds.engine_normoxia_condition_token,
            "engine_normoxia_pct_max": bundle.oxygen_thresholds.engine_normoxia_pct_max,
        },
        "negative_evidence_tokens": {
            "retracted": list(bundle.negative_evidence_tokens.retracted),
            "no_effect": list(bundle.negative_evidence_tokens.no_effect),
            "not_replicated": list(bundle.negative_evidence_tokens.not_replicated),
            "refuted": list(bundle.negative_evidence_tokens.refuted),
        },
        "rule_ids": sorted(bundle.rules.keys()),
        "hypothesis_ids": sorted(bundle.hypotheses.keys()),
        "program_ids": sorted(bundle.programs.keys()),
        "conflict_ids": sorted(bundle.conflicts.keys()),
        "target_mode_precedence": list(bundle.target_mode_precedence),
        "status_precedence": dict(sorted(bundle.status_precedence.items())),
        "limitation_ids": sorted(bundle.limitations.keys()),
    }
    encoded = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _parse_governance(raw_val: Any) -> GovernanceSpec:
    if raw_val is None:
        return GovernanceSpec(
            rule_set_id="default_rule_set",
            version="0.1.0",
            status="draft",
        )
    cfg = _require_mapping(raw_val, "model.governance")
    _reject_unknown_keys(cfg, {"rule_set_id", "version", "status"}, "model.governance")
    return GovernanceSpec(
        rule_set_id=_require_non_empty_str(cfg.get("rule_set_id"), "model.governance.rule_set_id"),
        version=_require_non_empty_str(cfg.get("version"), "model.governance.version"),
        status=_require_non_empty_str(cfg.get("status"), "model.governance.status"),
    )



DEFAULT_TARGET_MODE_PRECEDENCE: tuple[str, ...] = ("hard_abstention", "weak_inference")
DEFAULT_STATUS_PRECEDENCE_ORDER: tuple[str, ...] = (
    "contradicted",
    "not_supported_by_data",
    "supported",
    "compatible",
    "not_assessed",
)
DEFAULT_STATUS_PRECEDENCE: dict[str, int] = {
    name: len(DEFAULT_STATUS_PRECEDENCE_ORDER) - idx
    for idx, name in enumerate(DEFAULT_STATUS_PRECEDENCE_ORDER)
}


def _parse_target_mode_precedence(raw_val: Any) -> tuple[str, ...]:
    if raw_val is None:
        return DEFAULT_TARGET_MODE_PRECEDENCE
    items = _require_str_list(raw_val, "conflicts.target_mode_precedence", allow_empty=False)
    allowed = set(DEFAULT_TARGET_MODE_PRECEDENCE)
    seen: set[str] = set()
    ordered: list[str] = []
    for mode in items:
        if mode not in allowed:
            raise RulesValidationError(f"Unsupported target_mode in conflicts.target_mode_precedence: {mode!r}")
        if mode in seen:
            raise RulesValidationError(f"Duplicate target_mode in conflicts.target_mode_precedence: {mode!r}")
        seen.add(mode)
        ordered.append(mode)
    return tuple(ordered)



def _parse_status_precedence(raw_val: Any) -> dict[str, int]:
    if raw_val is None:
        return dict(DEFAULT_STATUS_PRECEDENCE)
    items = _require_str_list(raw_val, "conflicts.status_precedence", allow_empty=False)
    allowed = set(DEFAULT_STATUS_PRECEDENCE_ORDER)
    seen: set[str] = set()
    ordered: list[str] = []
    for status_name in items:
        normalized = status_name.strip().lower()
        if normalized not in allowed:
            raise RulesValidationError(
                f"Unsupported status in conflicts.status_precedence: {status_name!r}"
            )
        if normalized in seen:
            raise RulesValidationError(
                f"Duplicate status in conflicts.status_precedence: {status_name!r}"
            )
        seen.add(normalized)
        ordered.append(normalized)
    total = len(ordered)
    return {name: total - idx for idx, name in enumerate(ordered)}


def _parse_discriminating_measurements(raw_val: Any) -> tuple[DiscriminatingMeasurementSpec, ...]:
    if raw_val is None:
        return ()
    if not isinstance(raw_val, list):
        raise RulesValidationError("measurements.discriminating_measurements must be a list.")
    allowed_keys = {
        "measurement_id",
        "measurement",
        "recommended_assays",
        "discriminates",
        "rationale",
        "always",
        "when_bulk_and_composition_unknown_or_changed",
        "when_program_not_up",
        "when_nfkb_not_both_up",
    }
    specs: list[DiscriminatingMeasurementSpec] = []
    seen_ids: set[str] = set()
    for idx, item_raw in enumerate(raw_val):
        item = _require_mapping(item_raw, f"measurements.discriminating_measurements[{idx}]")
        _reject_unknown_keys(item, allowed_keys, f"measurements.discriminating_measurements[{idx}]")
        m_id = _require_non_empty_str(item.get("measurement_id"), f"discriminating_measurements[{idx}].measurement_id")
        if m_id in seen_ids:
            raise RulesValidationError(f"Duplicate measurement_id '{m_id}' in discriminating_measurements.")
        seen_ids.add(m_id)
        measurement = _require_non_empty_str(item.get("measurement"), f"discriminating_measurements[{idx}].measurement")
        assays = _require_str_list(item.get("recommended_assays"), f"discriminating_measurements[{idx}].recommended_assays")
        discrims = _require_str_list(item.get("discriminates"), f"discriminating_measurements[{idx}].discriminates")
        rationale = _require_non_empty_str(item.get("rationale"), f"discriminating_measurements[{idx}].rationale")
        always = bool(item.get("always", False))
        bulk_flag = bool(item.get("when_bulk_and_composition_unknown_or_changed", False))
        prog_not_up_raw = item.get("when_program_not_up")
        prog_not_up = (
            _require_non_empty_str(prog_not_up_raw, f"discriminating_measurements[{idx}].when_program_not_up")
            if prog_not_up_raw is not None
            else None
        )
        nfkb_flag = bool(item.get("when_nfkb_not_both_up", False))
        specs.append(
            DiscriminatingMeasurementSpec(
                measurement_id=m_id,
                measurement=measurement,
                recommended_assays=assays,
                discriminates=discrims,
                rationale=rationale,
                always=always,
                when_bulk_and_composition_unknown_or_changed=bulk_flag,
                when_program_not_up=prog_not_up,
                when_nfkb_not_both_up=nfkb_flag,
            )
        )
    return tuple(specs)


def _parse_decision_status_policy(raw_val: Any) -> DecisionStatusPolicySpec:
    if raw_val is None:
        return DecisionStatusPolicySpec()
    cfg = _require_mapping(raw_val, "model.decision_status_policy")
    _reject_unknown_keys(
        cfg,
        {
            "non_separable_pair",
            "non_separable_status",
            "composition_shift_hypothesis",
            "composition_shift_status",
            "supported_or_compatible_status",
            "hard_abstention_limitation",
        },
        "model.decision_status_policy",
    )
    pair_tuple = _require_str_list(
        cfg.get("non_separable_pair", ["H1", "H2"]),
        "decision_status_policy.non_separable_pair",
    )
    if len(pair_tuple) != 2:
        raise RulesValidationError("decision_status_policy.non_separable_pair must contain exactly 2 hypothesis IDs.")
    return DecisionStatusPolicySpec(
        non_separable_pair=(pair_tuple[0], pair_tuple[1]),
        non_separable_status=_require_non_empty_str(
            cfg.get("non_separable_status", "NON_EXCLUSIVE_NOT_SEPARABLE"),
            "decision_status_policy.non_separable_status",
        ),
        composition_shift_hypothesis=_require_non_empty_str(
            cfg.get("composition_shift_hypothesis", "H4"),
            "decision_status_policy.composition_shift_hypothesis",
        ),
        composition_shift_status=_require_non_empty_str(
            cfg.get("composition_shift_status", "WEAKLY_SUPPORTED"),
            "decision_status_policy.composition_shift_status",
        ),
        supported_or_compatible_status=_require_non_empty_str(
            cfg.get("supported_or_compatible_status", "WEAKLY_SUPPORTED"),
            "decision_status_policy.supported_or_compatible_status",
        ),
        hard_abstention_limitation=_require_non_empty_str(
            cfg.get(
                "hard_abstention_limitation",
                "Hard abstention triggered; hypothesis evaluation was not performed.",
            ),
            "decision_status_policy.hard_abstention_limitation",
        ),
    )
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
    _reject_unknown_keys(
        model_raw,
        {"schema_version", "model_id", "title", "context", "thresholds", "inference_modes", "rules", "scoring_policy", "governance", "decision_status_policy"},
        "il6_hypoxia_macrophage.yaml",
    )
    _reject_unknown_keys(hypotheses_raw, {"schema_version", "hypotheses"}, "hypotheses.yaml")
    _reject_unknown_keys(programs_raw, {"schema_version", "programs"}, "programs.yaml")
    _reject_unknown_keys(conflicts_raw, {"schema_version", "conflicts", "negative_evidence_tokens", "target_mode_precedence", "status_precedence"}, "conflicts.yaml")
    _reject_unknown_keys(limitations_raw, {"schema_version", "limitations"}, "limitations.yaml")
    _reject_unknown_keys(
        measurements_raw,
        {"schema_version", "allowed_statuses", "context_dimensions", "markers", "oxygen_thresholds", "discriminating_measurements"},
        "measurements.yaml",
    )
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
        _reject_unknown_keys(
            dim_cfg,
            {"allowed_values", "missing_values", "required_for_strong_inference"},
            f"context_dimensions.{dim_key}",
        )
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
        _reject_unknown_keys(m_cfg, {"unit", "default_missing_status"}, f"measurements.markers.{m_key}")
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

    oxygen_thresholds = _parse_oxygen_thresholds(measurements_raw.get("oxygen_thresholds"))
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
        _reject_unknown_keys(
            prog_cfg,
            {"title", "aggregation", "min_active_markers", "allow_partial", "on_conflict", "markers"},
            f"programs.{prog_id}",
        )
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
            _reject_unknown_keys(m_item, {"name", "expected_direction", "weight"}, f"programs.{prog_id}.markers[{idx}]")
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
        _reject_unknown_keys(
            lim,
            {"limitation_id", "code", "text", "affects_mode", "blocks_conditional_inference", "severity", "target_mode"},
            f"limitations[{idx}]",
        )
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
        target_mode: str | None = None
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
    _reject_unknown_keys(ctx_cfg, {"required_fields", "optional_fields"}, "model.context")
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
        _reject_unknown_keys(
            r_map,
            {"id", "description", "rationale_template", "when_all", "when_any", "when_missing_context", "when_conflict", "supports_hypotheses", "attach_limitation"},
            f"model.rules[{idx}]",
        )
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
        attach_limitation: str | None = None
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
        _reject_unknown_keys(
            h_map,
            {"id", "title", "default_rationale", "supporting_rules", "programs", "conflicting_hypotheses"},
            f"hypotheses[{idx}]",
        )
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

    negative_evidence_tokens = _parse_negative_evidence_tokens(conflicts_raw.get("negative_evidence_tokens"))
    conflicts: dict[str, ConflictSpec] = {}
    for idx, c_raw in enumerate(conflicts_list_raw):
        c_map = _require_mapping(c_raw, f"conflicts[{idx}]")
        _reject_unknown_keys(
            c_map,
            {
                "id",
                "kind",
                "blocks_conditional_inference",
                "target_mode",
                "rationale",
                "left",
                "right",
                "within_program",
                "on_mixed_directions",
            },
            f"conflicts[{idx}]",
        )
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
            _reject_unknown_keys(
                side_map,
                {"program", "hypothesis", "state", "active"},
                f"conflicts[{idx}].{side_name}",
            )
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
    _reject_unknown_keys(
        scoring_policy_raw,
        {"default_source_weight", "conflict_penalty_factor", "min_support_threshold", "source_weights"},
        "model.scoring_policy",
    )
    governance = _parse_governance(model_raw.get("governance"))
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

    target_mode_precedence = _parse_target_mode_precedence(conflicts_raw.get("target_mode_precedence"))
    status_precedence = _parse_status_precedence(conflicts_raw.get("status_precedence"))
    discriminating_measurements_spec = _parse_discriminating_measurements(
        measurements_raw.get("discriminating_measurements")
    )
    decision_status_policy_spec = _parse_decision_status_policy(
        model_raw.get("decision_status_policy")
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
        oxygen_thresholds=oxygen_thresholds,
        target_mode_precedence=target_mode_precedence,
        status_precedence=_freeze_mapping(status_precedence),
        negative_evidence_tokens=negative_evidence_tokens,
        governance=governance,
        discriminating_measurements=discriminating_measurements_spec,
        decision_status_policy=decision_status_policy_spec,
    )
