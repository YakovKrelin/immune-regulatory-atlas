from __future__ import annotations

import pytest

from hypothesis_engine_v0_1.provenance_layer import (
    ProvenanceEntityKind,
    ProvenanceLayer,
    ProvenanceRecord,
)


def test_full_provenance_chain_across_entities_and_versions() -> None:
    layer = ProvenanceLayer()

    r_source = ProvenanceRecord(
        provenance_id="PROV_SRC_1",
        entity_kind=ProvenanceEntityKind.SOURCE,
        entity_id="GSE_IL6_HYPOXIA",
        source_id="GSE_IL6_HYPOXIA",
    )
    r_graph_ver = ProvenanceRecord(
        provenance_id="PROV_GRAPH_V1",
        entity_kind=ProvenanceEntityKind.GRAPH_VERSION,
        entity_id="graph_v0.1.0",
        graph_version="v0.1.0",
    )
    r_rule_ver = ProvenanceRecord(
        provenance_id="PROV_RULE_V1",
        entity_kind=ProvenanceEntityKind.RULE_VERSION,
        entity_id="il6_hypoxia_macrophage_rules@v0.1.0",
        rule_version="v0.1.0",
        bundle_hash="067355ae1a7513722c66cf247be6e9bba13abfc4222b6ba8506b6b93c14ee730",
    )
    r_model_ver = ProvenanceRecord(
        provenance_id="PROV_MODEL_V1",
        entity_kind=ProvenanceEntityKind.MODEL_VERSION,
        entity_id="qwen2.5:14b",
        model_version="qwen2.5:14b",
    )
    r_obs = ProvenanceRecord(
        provenance_id="PROV_OBS_1",
        entity_kind=ProvenanceEntityKind.OBSERVATION,
        entity_id="OBS_IL6_UP_24H",
        source_id="GSE_IL6_HYPOXIA",
        graph_version="v0.1.0",
        parent_ids=("PROV_SRC_1", "PROV_GRAPH_V1"),
    )
    r_rule = ProvenanceRecord(
        provenance_id="PROV_RULE_1",
        entity_kind=ProvenanceEntityKind.RULE,
        entity_id="RULE_HYPOXIA_IL6_INDUCTION",
        rule_id="RULE_HYPOXIA_IL6_INDUCTION",
        rule_version="v0.1.0",
        parent_ids=("PROV_RULE_V1",),
    )
    r_hyp = ProvenanceRecord(
        provenance_id="PROV_HYP_1",
        entity_kind=ProvenanceEntityKind.HYPOTHESIS,
        entity_id="H_HYPOXIA_DRIVES_IL6",
        hypothesis_id="H_HYPOXIA_DRIVES_IL6",
        rule_id="RULE_HYPOXIA_IL6_INDUCTION",
        graph_version="v0.1.0",
        rule_version="v0.1.0",
        parent_ids=("PROV_OBS_1", "PROV_RULE_1"),
    )
    r_llm = ProvenanceRecord(
        provenance_id="PROV_LLM_1",
        entity_kind=ProvenanceEntityKind.LLM_OUTPUT,
        entity_id="RENDER_SUMMARY_001",
        hypothesis_id="H_HYPOXIA_DRIVES_IL6",
        model_version="qwen2.5:14b",
        llm_contract_id="llm_renderer_contract_v1",
        parent_ids=("PROV_HYP_1", "PROV_MODEL_V1"),
    )

    layer.add_many(
        [
            r_source,
            r_graph_ver,
            r_rule_ver,
            r_model_ver,
            r_obs,
            r_rule,
            r_hyp,
            r_llm,
        ]
    )

    chain = layer.lineage_chain("PROV_LLM_1")
    chain_ids = [item.provenance_id for item in chain]

    assert chain_ids[-1] == "PROV_LLM_1"
    assert "PROV_HYP_1" in chain_ids
    assert "PROV_OBS_1" in chain_ids
    assert "PROV_SRC_1" in chain_ids
    assert "PROV_MODEL_V1" in chain_ids

    summary = layer.summary_by_kind()
    assert summary["llm_output"] == 1
    assert summary["hypothesis"] == 1
    assert summary["observation"] == 1
    assert summary["rule"] == 1
    assert summary["source"] == 1
    assert summary["graph_version"] == 1
    assert summary["rule_version"] == 1
    assert summary["model_version"] == 1


def test_duplicate_provenance_id_raises_value_error() -> None:
    rec = ProvenanceRecord(
        provenance_id="DUP_001",
        entity_kind=ProvenanceEntityKind.OBSERVATION,
        entity_id="OBS_1",
    )
    layer = ProvenanceLayer(records=[rec])

    with pytest.raises(ValueError, match="Duplicate provenance_id"):
        layer.add_record(rec)


def test_records_for_entity_filters_by_kind() -> None:
    r1 = ProvenanceRecord(
        provenance_id="P1",
        entity_kind=ProvenanceEntityKind.HYPOTHESIS,
        entity_id="H1",
    )
    r2 = ProvenanceRecord(
        provenance_id="P2",
        entity_kind=ProvenanceEntityKind.LLM_OUTPUT,
        entity_id="H1",
    )
    layer = ProvenanceLayer(records=[r1, r2])

    assert [r.provenance_id for r in layer.records_for_entity("H1")] == ["P1", "P2"]
    assert [
        r.provenance_id
        for r in layer.records_for_entity("H1", ProvenanceEntityKind.LLM_OUTPUT)
    ] == ["P2"]


def test_missing_provenance_lineage_returns_empty_list() -> None:
    layer = ProvenanceLayer()
    assert layer.lineage_chain("NON_EXISTENT") == []


def test_provenance_record_rejects_blank_required_fields() -> None:
    for bad_prov_id in ("", "   "):
        with pytest.raises(ValueError, match="provenance_id"):
            ProvenanceRecord(
                provenance_id=bad_prov_id,
                entity_kind=ProvenanceEntityKind.SOURCE,
                entity_id="SRC_1",
            )

    for bad_entity_id in ("", " \t "):
        with pytest.raises(ValueError, match="entity_id"):
            ProvenanceRecord(
                provenance_id="PROV_1",
                entity_kind=ProvenanceEntityKind.SOURCE,
                entity_id=bad_entity_id,
            )


def test_get_by_id_and_missing_parent_in_lineage_chain() -> None:
    orphan = ProvenanceRecord(
        provenance_id="PROV_CHILD",
        entity_kind=ProvenanceEntityKind.HYPOTHESIS,
        entity_id="H_CHILD",
        parent_ids=("PROV_MISSING_PARENT",),
    )
    layer = ProvenanceLayer(records=[orphan])

    assert layer.get_by_id("PROV_CHILD") == orphan
    assert layer.get_by_id("PROV_UNKNOWN") is None

    chain = layer.lineage_chain("PROV_CHILD")
    assert [item.provenance_id for item in chain] == ["PROV_CHILD"]


def test_summary_by_kind_includes_zero_counts_for_unused_kinds() -> None:
    layer = ProvenanceLayer(
        records=[
            ProvenanceRecord(
                provenance_id="PROV_ONLY_SRC",
                entity_kind=ProvenanceEntityKind.SOURCE,
                entity_id="SRC_ONLY",
            )
        ]
    )
    summary = layer.summary_by_kind()
    assert summary[ProvenanceEntityKind.SOURCE.value] == 1
    for kind in ProvenanceEntityKind:
        if kind != ProvenanceEntityKind.SOURCE:
            assert summary[kind.value] == 0


def test_provenance_record_rejects_blank_required_fields() -> None:
    for bad_prov_id in ("", "   "):
        with pytest.raises(ValueError, match="provenance_id"):
            ProvenanceRecord(
                provenance_id=bad_prov_id,
                entity_kind=ProvenanceEntityKind.SOURCE,
                entity_id="SRC_1",
            )

    for bad_entity_id in ("", " \t "):
        with pytest.raises(ValueError, match="entity_id"):
            ProvenanceRecord(
                provenance_id="PROV_1",
                entity_kind=ProvenanceEntityKind.SOURCE,
                entity_id=bad_entity_id,
            )


def test_get_by_id_and_missing_parent_in_lineage_chain() -> None:
    orphan = ProvenanceRecord(
        provenance_id="PROV_CHILD",
        entity_kind=ProvenanceEntityKind.HYPOTHESIS,
        entity_id="H_CHILD",
        parent_ids=("PROV_MISSING_PARENT",),
    )
    layer = ProvenanceLayer(records=[orphan])

    assert layer.get_by_id("PROV_CHILD") == orphan
    assert layer.get_by_id("PROV_UNKNOWN") is None

    chain = layer.lineage_chain("PROV_CHILD")
    assert [item.provenance_id for item in chain] == ["PROV_CHILD"]


def test_summary_by_kind_includes_zero_counts_for_unused_kinds() -> None:
    layer = ProvenanceLayer(
        records=[
            ProvenanceRecord(
                provenance_id="PROV_ONLY_SRC",
                entity_kind=ProvenanceEntityKind.SOURCE,
                entity_id="SRC_ONLY",
            )
        ]
    )
    summary = layer.summary_by_kind()
    assert summary[ProvenanceEntityKind.SOURCE.value] == 1
    for kind in ProvenanceEntityKind:
        if kind != ProvenanceEntityKind.SOURCE:
            assert summary[kind.value] == 0


def test_provenance_record_rejects_blank_required_fields() -> None:
    for bad_prov_id in ("", "   "):
        with pytest.raises(ValueError, match="provenance_id"):
            ProvenanceRecord(
                provenance_id=bad_prov_id,
                entity_kind=ProvenanceEntityKind.SOURCE,
                entity_id="SRC_1",
            )

    for bad_entity_id in ("", " \t "):
        with pytest.raises(ValueError, match="entity_id"):
            ProvenanceRecord(
                provenance_id="PROV_1",
                entity_kind=ProvenanceEntityKind.SOURCE,
                entity_id=bad_entity_id,
            )


def test_get_by_id_and_missing_parent_in_lineage_chain() -> None:
    orphan = ProvenanceRecord(
        provenance_id="PROV_CHILD",
        entity_kind=ProvenanceEntityKind.HYPOTHESIS,
        entity_id="H_CHILD",
        parent_ids=("PROV_MISSING_PARENT",),
    )
    layer = ProvenanceLayer(records=[orphan])

    assert layer.get_by_id("PROV_CHILD") == orphan
    assert layer.get_by_id("PROV_UNKNOWN") is None

    chain = layer.lineage_chain("PROV_CHILD")
    assert [item.provenance_id for item in chain] == ["PROV_CHILD"]


def test_summary_by_kind_includes_zero_counts_for_unused_kinds() -> None:
    layer = ProvenanceLayer(
        records=[
            ProvenanceRecord(
                provenance_id="PROV_ONLY_SRC",
                entity_kind=ProvenanceEntityKind.SOURCE,
                entity_id="SRC_ONLY",
            )
        ]
    )
    summary = layer.summary_by_kind()
    assert summary[ProvenanceEntityKind.SOURCE.value] == 1
    for kind in ProvenanceEntityKind:
        if kind != ProvenanceEntityKind.SOURCE:
            assert summary[kind.value] == 0
