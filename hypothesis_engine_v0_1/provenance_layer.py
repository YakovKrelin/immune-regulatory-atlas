from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Iterable


class ProvenanceEntityKind(str, Enum):
    """Artifact and reasoning entities tracked in the Provenance layer."""

    OBSERVATION = "observation"
    RULE = "rule"
    HYPOTHESIS = "hypothesis"
    SOURCE = "source"
    GRAPH_VERSION = "graph_version"
    RULE_VERSION = "rule_version"
    MODEL_VERSION = "model_version"
    LLM_OUTPUT = "llm_output"


@dataclass(frozen=True)
class ProvenanceRecord:
    """Immutable provenance record linking an entity to upstream inputs and versions."""

    provenance_id: str
    entity_kind: ProvenanceEntityKind
    entity_id: str
    source_id: str | None = None
    rule_id: str | None = None
    hypothesis_id: str | None = None
    graph_version: str | None = None
    rule_version: str | None = None
    model_version: str | None = None
    llm_contract_id: str | None = None
    bundle_hash: str | None = None
    parent_ids: tuple[str, ...] = ()
    created_at_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.provenance_id.strip():
            raise ValueError("provenance_id must be non-empty")
        if not self.entity_id.strip():
            raise ValueError("entity_id must be non-empty")


@dataclass
class ProvenanceLayer:
    """Registry and lineage tracker across observations, rules, hypotheses, versions, and LLM outputs."""

    records: list[ProvenanceRecord] = field(default_factory=list)

    def add_record(self, record: ProvenanceRecord) -> None:
        if any(r.provenance_id == record.provenance_id for r in self.records):
            raise ValueError(f"Duplicate provenance_id: {record.provenance_id}")
        self.records.append(record)

    def add_many(self, records: Iterable[ProvenanceRecord]) -> None:
        for item in records:
            self.add_record(item)

    def get_by_id(self, provenance_id: str) -> ProvenanceRecord | None:
        for item in self.records:
            if item.provenance_id == provenance_id:
                return item
        return None

    def records_for_entity(
        self, entity_id: str, kind: ProvenanceEntityKind | None = None
    ) -> list[ProvenanceRecord]:
        matched: list[ProvenanceRecord] = []
        for item in self.records:
            if item.entity_id == entity_id and (kind is None or item.entity_kind == kind):
                matched.append(item)
        return matched

    def lineage_chain(self, provenance_id: str) -> list[ProvenanceRecord]:
        """Return ordered ancestor-to-target lineage records for a provenance entry."""
        by_id = {item.provenance_id: item for item in self.records}
        target = by_id.get(provenance_id)
        if target is None:
            return []

        visited: set[str] = set()
        ordered: list[ProvenanceRecord] = []

        def _walk(node: ProvenanceRecord) -> None:
            if node.provenance_id in visited:
                return
            visited.add(node.provenance_id)
            for parent_id in node.parent_ids:
                parent = by_id.get(parent_id)
                if parent is not None:
                    _walk(parent)
            ordered.append(node)

        _walk(target)
        return ordered

    def summary_by_kind(self) -> dict[str, int]:
        counts: dict[str, int] = {kind.value: 0 for kind in ProvenanceEntityKind}
        for item in self.records:
            counts[item.entity_kind.value] += 1
        return counts
