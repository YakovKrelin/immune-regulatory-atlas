from __future__ import annotations
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Mapping

EXPECTED_AXES: tuple[str, ...] = (
    "inflammation_core_rules",
    "interferon_response_rules",
    "tnf_nfkb_rules",
    "il1_inflammasome_rules",
    "hypoxia_metabolic_stress_rules",
    "cell_composition_rules",
    "antigen_presentation_rules",
    "immune_regulation_rules",
)

_UNMEASURED_MARKERS: frozenset[str] = frozenset(
    {"NOT_MEASURED", "UNMEASURED", "MISSING", "NA", "N/A", "NONE", ""}
)


def _default_config_path() -> Path:
    return Path(__file__).resolve().parents[2] / "config" / "recommended_96_factors.json"


def load_recommended_96_factors(config_path: Path | None = None) -> dict[str, list[str]]:
    path = config_path if config_path is not None else _default_config_path()
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict):
        raise ValueError("recommended_96_factors.json must decode to a JSON object")

    normalized: dict[str, list[str]] = {}
    for axis in EXPECTED_AXES:
        if axis not in raw or not isinstance(raw[axis], list):
            raise ValueError(f"Missing or invalid factor list for axis '{axis}'")
        factors = [str(item).strip() for item in raw[axis] if str(item).strip()]
        if len(factors) != 12:
            raise ValueError(f"Axis '{axis}' must have exactly 12 factors, got {len(factors)}")
        normalized[axis] = factors
    return normalized


def _is_explicitly_not_measured(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().upper() in _UNMEASURED_MARKERS
    return False


def _classify_coverage_tier(ratio: float) -> str:
    if ratio >= 0.75:
        return "HIGH"
    if ratio >= 0.40:
        return "MODERATE"
    return "LOW_COVERAGE"


@dataclass(frozen=True)
class AxisCompleteness:
    axis_name: str
    total_factors: int
    measured_count: int
    not_measured_count: int
    missing_count: int
    completeness_ratio: float
    coverage_tier: str
    measured_factors: tuple[str, ...]
    not_measured_factors: tuple[str, ...]
    missing_factors: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "axis_name": self.axis_name,
            "total_factors": self.total_factors,
            "measured_count": self.measured_count,
            "not_measured_count": self.not_measured_count,
            "missing_count": self.missing_count,
            "completeness_ratio": self.completeness_ratio,
            "coverage_tier": self.coverage_tier,
            "measured_factors": list(self.measured_factors),
            "not_measured_factors": list(self.not_measured_factors),
            "missing_factors": list(self.missing_factors),
        }


@dataclass(frozen=True)
class AtlasCompletenessReport:
    total_slots: int
    measured_total: int
    not_measured_total: int
    missing_total: int
    overall_completeness_ratio: float
    axes: dict[str, AxisCompleteness]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_slots": self.total_slots,
            "measured_total": self.measured_total,
            "not_measured_total": self.not_measured_total,
            "missing_total": self.missing_total,
            "overall_completeness_ratio": self.overall_completeness_ratio,
            "axes": {
                axis_name: axis_report.to_dict()
                for axis_name, axis_report in self.axes.items()
            },
        }

    def to_json(self, *, indent: int | None = 2, ensure_ascii: bool = False) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=ensure_ascii)


def evaluate_axis_completeness(
    observations: Mapping[str, Any],
    *,
    config_path: Path | None = None,
) -> AtlasCompletenessReport:
    schema = load_recommended_96_factors(config_path=config_path)

    # Normalize lookup keys case-insensitively while preserving exact factor names
    lookup: dict[str, Any] = {}
    for key, val in observations.items():
        norm_key = str(key).strip().upper()
        if norm_key and norm_key not in lookup:
            lookup[norm_key] = val

    axes_report: dict[str, AxisCompleteness] = {}
    measured_total = 0
    not_measured_total = 0
    missing_total = 0

    for axis_name, factors in schema.items():
        measured: list[str] = []
        not_measured: list[str] = []
        missing: list[str] = []

        for factor in factors:
            f_upper = factor.upper()
            if f_upper not in lookup:
                missing.append(factor)
            elif _is_explicitly_not_measured(lookup[f_upper]):
                not_measured.append(factor)
            else:
                measured.append(factor)

        total = len(factors)
        m_cnt = len(measured)
        nm_cnt = len(not_measured)
        ms_cnt = len(missing)
        ratio = round(m_cnt / total, 4) if total else 0.0

        measured_total += m_cnt
        not_measured_total += nm_cnt
        missing_total += ms_cnt

        axes_report[axis_name] = AxisCompleteness(
            axis_name=axis_name,
            total_factors=total,
            measured_count=m_cnt,
            not_measured_count=nm_cnt,
            missing_count=ms_cnt,
            completeness_ratio=ratio,
            coverage_tier=_classify_coverage_tier(ratio),
            measured_factors=tuple(measured),
            not_measured_factors=tuple(not_measured),
            missing_factors=tuple(missing),
        )

    total_slots = sum(ax.total_factors for ax in axes_report.values())
    overall_ratio = round(measured_total / total_slots, 4) if total_slots else 0.0

    return AtlasCompletenessReport(
        total_slots=total_slots,
        measured_total=measured_total,
        not_measured_total=not_measured_total,
        missing_total=missing_total,
        overall_completeness_ratio=overall_ratio,
        axes=axes_report,
    )
