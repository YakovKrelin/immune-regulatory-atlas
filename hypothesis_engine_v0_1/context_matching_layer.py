from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping


class ContextMatchStatus(str, Enum):
    """Alignment status between a target context and an evidence or hypothesis context."""

    EXACT_MATCH = "exact_match"
    PARTIAL_MATCH = "partial_match"
    MISMATCH = "mismatch"
    INSUFFICIENT_CONTEXT = "insufficient_context"


@dataclass(frozen=True)
class ContextMatchResult:
    """Detailed evaluation of how a candidate context aligns with a target context."""

    target_context: dict[str, Any]
    candidate_context: dict[str, Any]
    status: ContextMatchStatus
    match_score: float
    matched_keys: tuple[str, ...]
    mismatched_keys: tuple[str, ...]
    missing_keys: tuple[str, ...]

    def __post_init__(self) -> None:
        if not (0.0 <= self.match_score <= 1.0):
            raise ValueError("match_score must be between 0.0 and 1.0")


@dataclass
class ContextMatchingLayer:
    """Evaluates biological context compatibility across keys such as species, tissue, cell type, and condition."""

    required_keys: tuple[str, ...] = ()
    weights: dict[str, float] = field(default_factory=dict)

    def _key_weight(self, key: str) -> float:
        w = self.weights.get(key, 1.0)
        if w < 0.0:
            raise ValueError(f"Negative context weight for key '{key}' is not allowed")
        return w

    def match(
        self,
        target_context: Mapping[str, Any],
        candidate_context: Mapping[str, Any],
        *,
        strict_required: bool = False,
    ) -> ContextMatchResult:
        keys_to_check = list(dict.fromkeys([*self.required_keys, *target_context.keys()]))

        if not keys_to_check:
            return ContextMatchResult(
                target_context=dict(target_context),
                candidate_context=dict(candidate_context),
                status=ContextMatchStatus.EXACT_MATCH,
                match_score=1.0,
                matched_keys=(),
                mismatched_keys=(),
                missing_keys=(),
            )

        matched: list[str] = []
        mismatched: list[str] = []
        missing: list[str] = []

        total_weight = 0.0
        earned_weight = 0.0

        for key in keys_to_check:
            w = self._key_weight(key)
            total_weight += w
            expected_val = target_context.get(key)

            if key not in candidate_context or candidate_context.get(key) is None:
                missing.append(key)
            elif expected_val is None or candidate_context.get(key) == expected_val:
                matched.append(key)
                earned_weight += w
            else:
                mismatched.append(key)

        score = round(earned_weight / total_weight, 4) if total_weight > 0 else 1.0

        missing_required = [k for k in self.required_keys if k in missing]
        mismatched_required = [k for k in self.required_keys if k in mismatched]

        if strict_required and (missing_required or mismatched_required):
            status = ContextMatchStatus.MISMATCH
        elif mismatched and not matched:
            status = ContextMatchStatus.MISMATCH
        elif not matched and missing:
            status = ContextMatchStatus.INSUFFICIENT_CONTEXT
        elif not mismatched and not missing:
            status = ContextMatchStatus.EXACT_MATCH
        else:
            status = ContextMatchStatus.PARTIAL_MATCH

        return ContextMatchResult(
            target_context=dict(target_context),
            candidate_context=dict(candidate_context),
            status=status,
            match_score=score,
            matched_keys=tuple(matched),
            mismatched_keys=tuple(mismatched),
            missing_keys=tuple(missing),
        )

    def filter_compatible(
        self,
        target_context: Mapping[str, Any],
        candidates: list[tuple[str, Mapping[str, Any]]],
        *,
        min_score: float = 0.5,
        strict_required: bool = False,
    ) -> list[tuple[str, ContextMatchResult]]:
        if not (0.0 <= min_score <= 1.0):
            raise ValueError("min_score must be between 0.0 and 1.0")

        results: list[tuple[str, ContextMatchResult]] = []
        for item_id, cand_ctx in candidates:
            res = self.match(
                target_context,
                cand_ctx,
                strict_required=strict_required,
            )
            if res.status != ContextMatchStatus.MISMATCH and res.match_score >= min_score:
                results.append((item_id, res))
        return results
