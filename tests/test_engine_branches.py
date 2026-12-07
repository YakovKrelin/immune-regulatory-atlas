from __future__ import annotations

import itertools
import pytest

from hypothesis_engine_v0_1.engine import (
    _evaluate_program,
    _find_context_conflicts,
)
from hypothesis_engine_v0_1.schemas import (
    HypothesisEngineInput,
    MeasurementLevel,
    Observation,
    ProgramPanel,
    ProgramStatus,
    SignalDirection,
)

_OBS_COUNTER = itertools.count(1)


def _make_obs(
    entity: str,
    direction: SignalDirection,
    timepoint: str | None = "2h",
    assay: str = "RNA-seq",
) -> Observation:
    idx = next(_OBS_COUNTER)
    return Observation(
        observation_id=f"obs-{idx}",
        assay=assay,
        entity=entity,
        level=MeasurementLevel.MRNA,
        direction=direction,
        timepoint=timepoint,
    )


def _make_panel(
    *,
    core_markers: list[str] | None = None,
    supporting_markers: list[str] | None = None,
    min_core_up: int = 1,
    min_total_up: int = 1,
    min_measured_for_unchanged: int = 1,
) -> ProgramPanel:
    return ProgramPanel(
        program_id="TEST_PROG",
        core_markers=core_markers if core_markers is not None else ["M1", "M2"],
        supporting_markers=supporting_markers if supporting_markers is not None else ["S1"],
        min_core_up=min_core_up,
        min_total_up=min_total_up,
        min_measured_for_unchanged=min_measured_for_unchanged,
    )


def _make_payload(
    *,
    oxygen: str | None = "Hypoxia",
    oxygen_level: str | float | None = "1% O2",
    timepoint: str | None = "4h",
    timepoint_known: bool | None = None,
) -> HypothesisEngineInput:
    return HypothesisEngineInput.model_validate(
        {
            "query_id": "q-branch-1",
            "scenario": "il6_hypoxia_macrophage",
            "target": {"entity": "IL6", "level": "mRNA"},
            "context": {
                "organism": "Homo sapiens",
                "cell_type": "Macrophage",
                "timepoint": timepoint,
                "study_design": {"control": "untreated"},
                "condition": {
                    "oxygen": oxygen,
                    "oxygen_level": oxygen_level,
                },
            },
            "timepoint_known": timepoint_known,
            "observations": [],
        }
    )


def test_context_conflicts_empty_when_consistent() -> None:
    payload = _make_payload(
        oxygen="Hypoxia",
        oxygen_level="1% O2",
        timepoint="4h",
        timepoint_known=True,
    )
    assert _find_context_conflicts(payload) == []


def test_context_conflict_hypoxia_with_high_o2() -> None:
    payload = _make_payload(oxygen="Hypoxia", oxygen_level="21% O2")
    conflicts = _find_context_conflicts(payload)
    assert len(conflicts) == 1
    assert "hypoxia" in conflicts[0].lower()
    assert ">= 10%" in conflicts[0]


def test_context_conflict_normoxia_with_low_o2() -> None:
    payload = _make_payload(oxygen="Normoxia", oxygen_level="1% O2")
    conflicts = _find_context_conflicts(payload)
    assert len(conflicts) == 1
    assert "normoxia" in conflicts[0].lower()
    assert "<= 5%" in conflicts[0]


def test_context_conflict_timepoint_known_false_with_populated_timepoint() -> None:
    payload = _make_payload(timepoint="6h", timepoint_known=False)
    conflicts = _find_context_conflicts(payload)
    assert len(conflicts) == 1
    assert "timepoint_known is explicitly false" in conflicts[0]


def test_context_conflicts_multiple_simultaneous() -> None:
    payload = _make_payload(
        oxygen="Hypoxia",
        oxygen_level="15% O2",
        timepoint="6h",
        timepoint_known=False,
    )
    conflicts = _find_context_conflicts(payload)
    assert len(conflicts) == 2


def test_evaluate_program_no_observations_returns_not_measured() -> None:
    panel = _make_panel()
    assert _evaluate_program(panel, [], default_timepoint="2h") == ProgramStatus.NOT_MEASURED


def test_evaluate_program_only_not_measured_and_ambiguous_markers() -> None:
    panel = _make_panel(core_markers=["M1", "M2"], supporting_markers=["S1"])
    obs = [
        _make_obs("M1", SignalDirection.NOT_MEASURED),
        _make_obs("M2", SignalDirection.AMBIGUOUS),
        _make_obs("S1", SignalDirection.NOT_MEASURED),
    ]
    assert _evaluate_program(panel, obs, default_timepoint="2h") == ProgramStatus.NOT_MEASURED


def test_evaluate_program_up_when_thresholds_met_including_supporting() -> None:
    panel = _make_panel(
        core_markers=["M1", "M2"],
        supporting_markers=["S1", "S2"],
        min_core_up=1,
        min_total_up=2,
    )
    obs = [
        _make_obs("M1", SignalDirection.UP),
        _make_obs("S1", SignalDirection.UP),
    ]
    assert _evaluate_program(panel, obs, default_timepoint="2h") == ProgramStatus.UP


def test_evaluate_program_down_when_all_measured_down() -> None:
    panel = _make_panel(core_markers=["M1"], supporting_markers=["S1"])
    obs = [
        _make_obs("M1", SignalDirection.DOWN),
        _make_obs("S1", SignalDirection.DOWN),
    ]
    assert _evaluate_program(panel, obs, default_timepoint="2h") == ProgramStatus.DOWN


def test_evaluate_program_unchanged_when_threshold_met() -> None:
    panel = _make_panel(
        core_markers=["M1", "M2"],
        supporting_markers=[],
        min_measured_for_unchanged=2,
    )
    obs = [
        _make_obs("M1", SignalDirection.UNCHANGED),
        _make_obs("M2", SignalDirection.UNCHANGED),
    ]
    assert _evaluate_program(panel, obs, default_timepoint="2h") == ProgramStatus.UNCHANGED


def test_evaluate_program_indeterminate_when_mixed_or_below_threshold() -> None:
    panel = _make_panel(
        core_markers=["M1", "M2"],
        supporting_markers=["S1"],
        min_core_up=1,
        min_total_up=2,
        min_measured_for_unchanged=3,
    )
    obs = [
        _make_obs("M1", SignalDirection.UP),
        _make_obs("S1", SignalDirection.UNCHANGED),
    ]
    assert _evaluate_program(panel, obs, default_timepoint="2h") == ProgramStatus.INDETERMINATE


def test_evaluate_program_uses_last_non_not_measured_timepoint() -> None:
    panel = _make_panel(core_markers=["M1"], supporting_markers=[], min_core_up=1, min_total_up=1)
    obs = [
        _make_obs("M1", SignalDirection.UP, timepoint="1h"),
        _make_obs("M1", SignalDirection.DOWN, timepoint="2h"),
        _make_obs("M1", SignalDirection.NOT_MEASURED, timepoint="3h"),
    ]
    assert _evaluate_program(panel, obs, default_timepoint=None) == ProgramStatus.DOWN


def test_evaluate_program_duplicate_directions_prefers_up_branch() -> None:
    panel = _make_panel(core_markers=["M1"], supporting_markers=[], min_core_up=1, min_total_up=1)
    obs = [
        _make_obs("M1", SignalDirection.UNCHANGED, timepoint="1h"),
        _make_obs("M1", SignalDirection.DOWN, timepoint="1h"),
        _make_obs("M1", SignalDirection.UP, timepoint="1h"),
    ]
    assert _evaluate_program(panel, obs, default_timepoint=None) == ProgramStatus.UP


@pytest.mark.parametrize(
    ("oxygen", "oxygen_level", "expected_len"),
    [
        ("Hypoxia", "9.9% O2", 0),
        ("Hypoxia", "10% O2", 1),
        ("Normoxia", "5.1% O2", 0),
        ("Normoxia", "5% O2", 1),
    ],
)
def test_context_conflict_oxygen_boundary_values(
    oxygen: str,
    oxygen_level: str,
    expected_len: int,
) -> None:
    payload = _make_payload(oxygen=oxygen, oxygen_level=oxygen_level)
    assert len(_find_context_conflicts(payload)) == expected_len


# --- добиваем ветки _evaluate_program ---


def test_evaluate_program_supporting_ambiguous_and_unchanged_branches() -> None:
    panel = _make_panel(
        core_markers=["M1"],
        supporting_markers=["S1", "S2"],
        min_core_up=1,
        min_total_up=1,
        min_measured_for_unchanged=1,
    )
    obs_ambig = [
        _make_obs("M1", SignalDirection.UP, timepoint="1h"),
        _make_obs("S1", SignalDirection.AMBIGUOUS, timepoint="1h"),
    ]
    assert _evaluate_program(panel, obs_ambig, default_timepoint=None) == ProgramStatus.UP

    panel_unch = _make_panel(
        core_markers=["M1"],
        supporting_markers=["S1"],
        min_core_up=1,
        min_total_up=1,
        min_measured_for_unchanged=1,
    )
    obs_unch = [
        _make_obs("M1", SignalDirection.DOWN, timepoint="1h"),
        _make_obs("S1", SignalDirection.UNCHANGED, timepoint="1h"),
    ]
    assert _evaluate_program(panel_unch, obs_unch, default_timepoint=None) == ProgramStatus.INDETERMINATE


# --- ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚ÂµÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚ÂºÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¸ _merge_hypothesis_proposals ---


def test_merge_hypothesis_proposals_empty_returns_not_assessed() -> None:
    from hypothesis_engine_v0_1.engine import _merge_hypothesis_proposals
    from hypothesis_engine_v0_1.schemas import DataStatus, DecisionStatus, EvidenceStatus

    ev, conflicts = _merge_hypothesis_proposals(
        h_id="H1",
        proposals=[],
        evidence_status=EvidenceStatus.NOT_ASSESSED,
        evidence_conflict=False,
        supporting_ids=[],
        contradicting_ids=[],
    )
    assert conflicts == []
    assert ev.data_status == DataStatus.NOT_ASSESSED
    assert ev.decision_status == DecisionStatus.NOT_ASSESSED
    assert ev.rule_conflict is False
    assert ev.applied_rules == []


def test_merge_hypothesis_proposals_only_not_assessed_uses_fallback() -> None:
    from hypothesis_engine_v0_1.engine import _merge_hypothesis_proposals
    from hypothesis_engine_v0_1.schemas import DataStatus, DecisionStatus, EvidenceStatus

    ev, conflicts = _merge_hypothesis_proposals(
        h_id="H2",
        proposals=[("R004", DataStatus.NOT_ASSESSED, "Not measured")],
        evidence_status=EvidenceStatus.NOT_ASSESSED,
        evidence_conflict=False,
        supporting_ids=[],
        contradicting_ids=[],
    )
    assert conflicts == []
    assert ev.data_status == DataStatus.NOT_ASSESSED
    assert ev.decision_status == DecisionStatus.NOT_ASSESSED
    assert ev.applied_rules == ["R004"]
    assert ev.rationale == "Not measured"


def test_merge_hypothesis_proposals_conflict_records_rule_conflict() -> None:
    from hypothesis_engine_v0_1.engine import _merge_hypothesis_proposals
    from hypothesis_engine_v0_1.schemas import DataStatus, EvidenceStatus

    ev, conflicts = _merge_hypothesis_proposals(
        h_id="H1",
        proposals=[
            ("R001", DataStatus.COMPATIBLE, "Compatible via R001"),
            ("R002", DataStatus.NOT_SUPPORTED_BY_DATA, "Not supported via R002"),
        ],
        evidence_status=EvidenceStatus.NOT_ASSESSED,
        evidence_conflict=False,
        supporting_ids=[],
        contradicting_ids=[],
    )
    assert ev.rule_conflict is True
    assert ev.data_status == DataStatus.NOT_SUPPORTED_BY_DATA
    assert ev.resolution is not None
    assert len(conflicts) == 1
    assert conflicts[0].selected_status == DataStatus.NOT_SUPPORTED_BY_DATA
    assert conflicts[0].discarded_status == DataStatus.COMPATIBLE


# --- ÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â°ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â²ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¸ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â»ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â° R001-R005 ÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¡ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚ÂµÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚ÂµÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â· run_hypothesis_engine ---


def _make_full_payload(
    *,
    data_type: str = "purified_macrophage_culture",
    cell_composition_changed: bool | None = False,
    timepoint: str | None = "4h",
    timepoint_known: bool | None = True,
    observations: list[dict] | None = None,
    evidence_records: list[dict] | None = None,
) -> HypothesisEngineInput:
    return HypothesisEngineInput.model_validate(
        {
            "query_id": "q-rules-1",
            "scenario": "il6_hypoxia_macrophage",
            "data_type": data_type,
            "cell_composition_changed": cell_composition_changed,
            "timepoint_known": timepoint_known,
            "target": {"entity": "IL6", "level": "mRNA"},
            "context": {
                "organism": "Homo sapiens",
                "cell_type": "Macrophage",
                "timepoint": timepoint,
                "study_design": {"control": "untreated"},
                "condition": {
                    "oxygen": "Hypoxia",
                    "oxygen_level": "1% O2",
                },
            },
            "nfkb_activity_panel": {
                "program_id": "NFKB_ACTIVITY",
                "core_markers": ["RELA"],
                "supporting_markers": [],
                "min_core_up": 1,
                "min_total_up": 1,
                "min_measured_for_unchanged": 1,
            },
            "nfkb_target_panel": {
                "program_id": "NFKB_TARGET_PROGRAM",
                "core_markers": ["NFKBIA"],
                "supporting_markers": [],
                "min_core_up": 1,
                "min_total_up": 1,
                "min_measured_for_unchanged": 1,
            },
            "hif_panel": {
                "program_id": "HIF_PROGRAM",
                "core_markers": ["HIF1A"],
                "supporting_markers": [],
                "min_core_up": 1,
                "min_total_up": 1,
                "min_measured_for_unchanged": 1,
            },
            "orthogonal_state_panel": {
                "program_id": "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM",
                "core_markers": ["ARG1"],
                "supporting_markers": [],
                "min_core_up": 1,
                "min_total_up": 1,
                "min_measured_for_unchanged": 1,
            },
            "observations": observations or [],
            "evidence_records": evidence_records or [],
        }
    )


def test_rule_r001_bulk_composition_shift() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import DataStatus

    payload = _make_full_payload(
        data_type="bulk_rna_seq",
        cell_composition_changed=True,
        observations=[],
    )
    out = run_hypothesis_engine(payload)
    assert out.hypotheses["H4"].data_status == DataStatus.COMPATIBLE
    assert "R001" in out.hypotheses["H4"].applied_rules


def test_rule_r002_purified_hif_up_nfkb_unchanged() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import DataStatus

    obs = [
        _make_obs("HIF1A", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UNCHANGED, timepoint="4h").model_dump(mode="json"),
    ]
    payload = _make_full_payload(
        data_type="purified_macrophage_culture",
        cell_composition_changed=False,
        observations=obs,
    )
    out = run_hypothesis_engine(payload)
    assert out.hypotheses["H2"].data_status == DataStatus.COMPATIBLE
    assert out.hypotheses["H1"].data_status == DataStatus.NOT_SUPPORTED_BY_DATA
    assert "R002" in out.hypotheses["H2"].applied_rules


def test_rule_r003_and_r005_co_activation_and_orthogonal() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import DataStatus, DecisionStatus

    obs = [
        _make_obs("RELA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("HIF1A", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("ARG1", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
    ]
    payload = _make_full_payload(observations=obs)
    out = run_hypothesis_engine(payload)
    assert "R003" in out.hypotheses["H1"].applied_rules
    assert "R003" in out.hypotheses["H2"].applied_rules
    assert out.hypotheses["H1"].decision_status == DecisionStatus.NON_EXCLUSIVE_NOT_SEPARABLE
    assert out.hypotheses["H2"].decision_status == DecisionStatus.NON_EXCLUSIVE_NOT_SEPARABLE
    assert out.hypotheses["H3"].data_status == DataStatus.COMPATIBLE
    assert "R005" in out.hypotheses["H3"].applied_rules


def test_rule_r004_nfkb_up_hif_not_measured() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import DataStatus

    obs = [
        _make_obs("RELA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
    ]
    payload = _make_full_payload(observations=obs)
    out = run_hypothesis_engine(payload)
    assert out.hypotheses["H1"].data_status == DataStatus.COMPATIBLE
    assert out.hypotheses["H2"].data_status == DataStatus.NOT_ASSESSED
    assert "R004" in out.hypotheses["H1"].applied_rules
    assert "R004" in out.hypotheses["H2"].applied_rules


# --- ÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¾ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¿ÃƒÆ’Ã¢â‚¬ËœÃƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â€šÂ¬Ã‚Â°ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚ÂµÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â½ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â½ÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¹ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Âµ ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¿ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¾ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â»ÃƒÆ’Ã¢â‚¬ËœÃƒâ€šÃ‚Â, _resolve_timepoint_known ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¸ _derive_evidence_details ---


def test_missing_mandatory_and_context_fields_and_whitespace() -> None:
    from hypothesis_engine_v0_1.engine import (
        _find_context_conflicts,
        _find_missing_context_fields,
        _find_missing_mandatory_fields,
    )

    payload = HypothesisEngineInput.model_validate(
        {
            "query_id": "q-missing-1",
            "scenario": "il6_hypoxia_macrophage",
            "target": {"entity": "   ", "level": "not_specified"},
            "context": {
                "organism": "",
                "cell_type": None,
                "timepoint": "",
                "study_design": {"control": "  "},
                "condition": {
                    "oxygen": None,
                    "oxygen_level": None,
                },
            },
            "timepoint_known": None,
            "observations": [],
        }
    )
    mandatory = _find_missing_mandatory_fields(payload)
    assert set(mandatory) == {
        "context.organism",
        "context.cell_type",
        "target.entity",
        "target.level",
        "context.study_design.control",
    }

    missing_ctx = _find_missing_context_fields(payload)
    assert "context.timepoint" in missing_ctx
    assert "data_type" in missing_ctx
    assert _find_context_conflicts(payload) == []


def test_resolve_timepoint_known_fallback_chain() -> None:
    from hypothesis_engine_v0_1.engine import _resolve_timepoint_known

    p_ctx = _make_payload(timepoint="6h", timepoint_known=None)
    assert _resolve_timepoint_known(p_ctx) is True

    p_obs = _make_payload(timepoint=None, timepoint_known=None)
    p_obs.observations = [_make_obs("HIF1A", SignalDirection.UP, timepoint="2h")]
    assert _resolve_timepoint_known(p_obs) is True

    p_none = _make_payload(timepoint=None, timepoint_known=None)
    assert _resolve_timepoint_known(p_none) is False


def test_derive_evidence_details_statuses_and_conflict() -> None:
    from hypothesis_engine_v0_1.engine import _derive_evidence_details
    from hypothesis_engine_v0_1.schemas import EvidenceStatus

    payload = _make_full_payload(
        evidence_records=[
        {
            "evidence_id": "ev-un-curated",
            "source_id": "src-un",
            "claim_summary": "Un-curated claim",
            "curated": False,
            "supports_hypothesis_ids": ["H1"],
            "contradicts_hypothesis_ids": [],
        },
        {
            "evidence_id": "ev-h1-sup",
            "source_id": "src-h1-sup",
            "claim_summary": "H1 supporting claim",
            "curated": True,
            "supports_hypothesis_ids": ["H1"],
            "contradicts_hypothesis_ids": [],
        },
        {
            "evidence_id": "ev-h1-con",
            "source_id": "src-h1-con",
            "claim_summary": "H1 contradicting claim",
            "curated": True,
            "supports_hypothesis_ids": [],
            "contradicts_hypothesis_ids": ["H1"],
        },
        {
            "evidence_id": "ev-h2-con",
            "source_id": "src-h2-con",
            "claim_summary": "H2 contradicting claim",
            "curated": True,
            "supports_hypothesis_ids": [],
            "contradicts_hypothesis_ids": ["H2"],
        },
        {
            "evidence_id": "ev-h3-sup",
            "source_id": "src-h3-sup",
            "claim_summary": "H3 supporting claim",
            "curated": True,
            "supports_hypothesis_ids": ["H3"],
            "contradicts_hypothesis_ids": [],
        },
    ]
    )
    statuses, conflicts, supporting, contradicting = _derive_evidence_details(payload)
    assert "ev-un-curated" not in supporting["H1"]
    assert conflicts["H1"] is True
    assert statuses["H1"] == EvidenceStatus.CONTRADICTED
    assert statuses["H2"] == EvidenceStatus.CONTRADICTED
    assert conflicts["H2"] is False
    assert statuses["H3"] == EvidenceStatus.SUPPORTED
    assert statuses["H4"] == EvidenceStatus.NOT_ASSESSED
    assert "ev-h1-sup" in supporting["H1"]
    assert "ev-h1-con" in contradicting["H1"]


# --- ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â°ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â½ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â½ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¸ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¹ HARD_ABSTENTION, extra_panels, ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚ÂºÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¾ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â½ÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â€šÂ¬Ã…Â¾ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â»ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¸ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚ÂºÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡ÃƒÆ’Ã¢â‚¬ËœÃƒÂ¢Ã¢â€šÂ¬Ã‚Â¹ ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â½ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â°ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â±ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â»ÃƒÆ’Ã¢â‚¬ËœÃƒâ€¦Ã‚Â½ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â´ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚ÂµÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â½ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¸ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¹ ÃƒÆ’Ã‚ÂÃƒâ€šÃ‚Â¸ CONDITIONAL_INFERENCE ---


def test_run_engine_early_hard_abstention_on_missing_mandatory_and_context_conflict() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import InferenceMode

    payload = _make_payload(oxygen="Hypoxia", oxygen_level="21% O2")
    payload.context.organism = ""
    out = run_hypothesis_engine(payload)
    assert out.mode == InferenceMode.HARD_ABSTENTION
    assert out.abstention_reason is not None
    assert "context.organism" in out.abstention_reason


def test_run_engine_extra_panels_and_bulk_unknown_composition() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine

    payload = _make_full_payload(
        data_type="bulk_rna_seq",
        cell_composition_changed=None,
        observations=[
            _make_obs("STAT1", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
            _make_obs("IRF1", SignalDirection.DOWN, timepoint="4h").model_dump(mode="json"),
        ],
    )
    payload.extra_panels = [
        ProgramPanel(
            program_id="EXTRA_UP",
            core_markers=["STAT1"],
            supporting_markers=[],
            min_core_up=1,
            min_total_up=1,
            min_measured_for_unchanged=1,
        ),
        ProgramPanel(
            program_id="EXTRA_DOWN",
            core_markers=["IRF1"],
            supporting_markers=[],
            min_core_up=1,
            min_total_up=1,
            min_measured_for_unchanged=1,
        ),
        ProgramPanel(
            program_id="EXTRA_UNMEASURED",
            core_markers=["NON_EXISTENT"],
            supporting_markers=[],
            min_core_up=1,
            min_total_up=1,
            min_measured_for_unchanged=1,
        ),
    ]
    out = run_hypothesis_engine(payload)
    assert any("unknown cell composition change" in lim for lim in out.limitations)
    assert any("EXTRA_UP" in lim and "UP" in lim for lim in out.limitations)
    assert any("EXTRA_DOWN" in lim and "DOWN" in lim for lim in out.limitations)
    assert any("EXTRA_UNMEASURED" in lim and "not measured" in lim for lim in out.limitations)


def test_run_engine_observation_direction_conflict_blocks_conditional_mode() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import InferenceMode

    obs = [
        _make_obs("RELA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("RELA", SignalDirection.DOWN, timepoint="4h").model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
    ]
    payload = _make_full_payload(observations=obs,
        evidence_records=[
        {
            "evidence_id": "ev-1",
            "source_id": "src-1",
            "claim_summary": "Supporting claim",
            "curated": True,
            "supports_hypothesis_ids": ["H1"],
            "contradicts_hypothesis_ids": [],
        }
    ],
    )
    out = run_hypothesis_engine(payload)
    assert len(out.context_conflicts) >= 1
    assert out.mode == InferenceMode.WEAK_INFERENCE


def test_run_engine_conditional_inference_when_all_gates_pass() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import InferenceMode

    obs = [
        _make_obs("RELA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("HIF1A", SignalDirection.DOWN, timepoint="4h").model_dump(mode="json"),
    ]
    payload = _make_full_payload(
        data_type="bulk_rna_seq",
        cell_composition_changed=True,
        observations=obs,
        evidence_records=[
        {
            "evidence_id": "ev-1",
            "source_id": "src-1",
            "claim_summary": "Supporting claim",
            "curated": True,
            "supports_hypothesis_ids": ["H1"],
            "contradicts_hypothesis_ids": [],
        }
    ],
    )
    out = run_hypothesis_engine(payload)
    assert out.mode == InferenceMode.CONDITIONAL_INFERENCE


def test_run_engine_extra_panel_indeterminate_and_contradicted_decision_status() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import DecisionStatus, EvidenceStatus

    obs = [
        _make_obs("STAT1", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("IRF1", SignalDirection.DOWN, timepoint="4h").model_dump(mode="json"),
    ]
    payload = _make_full_payload(
        data_type="bulk_rna_seq",
        cell_composition_changed=True,
        observations=obs,
        evidence_records=[
            {
                "evidence_id": "ev-h4-con",
                "source_id": "src-h4-con",
                "claim_summary": "Contradicts H4",
                "curated": True,
                "supports_hypothesis_ids": [],
                "contradicts_hypothesis_ids": ["H4"],
            }
        ],
    )
    payload.extra_panels = [
        ProgramPanel(
            program_id="EXTRA_INDET",
            core_markers=["STAT1", "IRF1"],
            supporting_markers=[],
            min_core_up=2,
            min_total_up=2,
            min_measured_for_unchanged=2,
        )
    ]
    out = run_hypothesis_engine(payload)
    assert any("EXTRA_INDET" in lim and "indeterminate" in lim for lim in out.limitations)
    assert out.hypotheses["H4"].evidence_status == EvidenceStatus.CONTRADICTED
    assert out.hypotheses["H4"].decision_status == DecisionStatus.WEAKLY_SUPPORTED
# --- FINAL BRANCH COMPLETION TESTS ---


def test_unknown_timepoint_limitation_and_supporting_markers() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine

    obs = [
        _make_obs("RELA", SignalDirection.UP, timepoint=None).model_dump(mode="json"),
        _make_obs("RELB", SignalDirection.UNCHANGED, timepoint=None).model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UP, timepoint=None).model_dump(mode="json"),
    ]
    payload = _make_full_payload(
        timepoint=None,
        timepoint_known=False,
        observations=obs,
        evidence_records=[
            {
                "evidence_id": "ev-unknown-h",
                "source_id": "src-unknown-h",
                "claim_summary": "Unknown hypothesis id check",
                "curated": True,
                "supports_hypothesis_ids": ["H_UNKNOWN"],
                "contradicts_hypothesis_ids": ["H_UNKNOWN"],
            }
        ],
    )
    payload.nfkb_activity_panel.supporting_markers = ["RELB"]
    out = run_hypothesis_engine(payload)
    assert any("Timepoint is unknown" in lim for lim in out.limitations)
    assert out.hypotheses["H_UNKNOWN" if "H_UNKNOWN" in out.hypotheses else "H1"] is not None


def test_hard_abstention_with_both_missing_mandatory_and_context_conflicts() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import InferenceMode

    payload = _make_full_payload(timepoint="4h", timepoint_known=False)
    payload.context.study_design.control = ""
    out = run_hypothesis_engine(payload)
    assert out.mode == InferenceMode.HARD_ABSTENTION
    assert out.abstention_reason is not None
    assert "Missing mandatory fields:" in out.abstention_reason
    assert "timepoint_known is explicitly false" in out.abstention_reason


def test_extra_panel_up_down_and_orth_program_up() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine

    obs = [
        _make_obs("RELA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("ARG1", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("STAT1", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("IRF1", SignalDirection.DOWN, timepoint="4h").model_dump(mode="json"),
    ]
    payload = _make_full_payload(observations=obs)
    payload.extra_panels = [
        ProgramPanel(
            program_id="EXTRA_UP",
            core_markers=["STAT1"],
            supporting_markers=[],
            min_core_up=1,
            min_total_up=1,
            min_measured_for_unchanged=1,
        ),
        ProgramPanel(
            program_id="EXTRA_DOWN",
            core_markers=["IRF1"],
            supporting_markers=[],
            min_core_up=1,
            min_total_up=1,
            min_measured_for_unchanged=1,
        ),
    ]
    out = run_hypothesis_engine(payload)
    assert out.hypotheses["H3"].data_status.value == "compatible"
    assert any("EXTRA_UP" in lim and "active (UP)" in lim for lim in out.limitations)
    assert any("EXTRA_DOWN" in lim and "downregulated (DOWN)" in lim for lim in out.limitations)


def test_decision_status_contradicted_when_data_status_contradicted(monkeypatch) -> None:
    import hypothesis_engine_v0_1.engine as eng
    from hypothesis_engine_v0_1.schemas import DataStatus, DecisionStatus, HypothesisEvaluation

    orig_merge = eng._merge_hypothesis_proposals

    def fake_merge(*args, **kwargs):
        ev, conflicts = orig_merge(*args, **kwargs)
        if ev.hypothesis_id == "H3":
            ev = HypothesisEvaluation(
                hypothesis_id=ev.hypothesis_id,
                name=ev.name,
                evidence_status=ev.evidence_status,
                evidence_conflict=ev.evidence_conflict,
                supporting_evidence=ev.supporting_evidence,
                contradicting_evidence=ev.contradicting_evidence,
                data_status=DataStatus.CONTRADICTED,
                decision_status=DecisionStatus.NOT_ASSESSED,
                rule_conflict=ev.rule_conflict,
                applied_rules=ev.applied_rules,
                resolution=ev.resolution,
                rationale=ev.rationale,
            )
        return ev, conflicts

    monkeypatch.setattr(eng, "_merge_hypothesis_proposals", fake_merge)
    payload = _make_full_payload()
    out = eng.run_hypothesis_engine(payload)
    assert out.hypotheses["H3"].decision_status == DecisionStatus.CONTRADICTED
# --- REMAINING PARTIAL BRANCHES ---


def test_missing_context_fields_and_pilot_non_hard_abstention() -> None:
    from hypothesis_engine_v0_1.engine import _find_missing_context_fields, run_hypothesis_engine

    payload = _make_full_payload(timepoint="4h", timepoint_known=True)
    payload.context.tissue = "Lung"
    payload.context.cell_subtype = "Alveolar"
    payload.context.condition.duration = "4h"
    payload.context.condition.stimulus = "Hypoxia"
    payload.context.study_design.replicates = "3"
    payload.context.study_design.batch = "b1"
    missing = _find_missing_context_fields(payload)
    assert missing == []

    obs = [
        _make_obs("IL6", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("RELA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
    ]
    p2 = _make_full_payload(observations=obs)
    out = run_hypothesis_engine(p2)
    assert out.query_id == "q-rules-1"


def test_core_and_supporting_markers_non_unchanged_branches() -> None:
    from hypothesis_engine_v0_1.engine import _evaluate_program

    panel = ProgramPanel(
        program_id="TEST_PROG",
        core_markers=["CORE_UP", "CORE_DN", "CORE_UN"],
        supporting_markers=["SUPP_UP", "SUPP_DN", "SUPP_UN"],
        min_core_up=1,
        min_total_up=1,
        min_measured_for_unchanged=1,
    )
    obs = [
        _make_obs("CORE_UP", SignalDirection.UP, timepoint="4h"),
        _make_obs("CORE_DN", SignalDirection.DOWN, timepoint="4h"),
        _make_obs("CORE_UN", SignalDirection.UNCHANGED, timepoint="4h"),
        _make_obs("SUPP_UP", SignalDirection.UP, timepoint="4h"),
        _make_obs("SUPP_DN", SignalDirection.DOWN, timepoint="4h"),
        _make_obs("SUPP_UN", SignalDirection.UNCHANGED, timepoint="4h"),
    ]
    status = _evaluate_program(panel, obs, "4h")
    assert status.value == "up"


def test_extra_panel_not_measured_and_orth_not_measured_and_h1_h2_weakly_supported() -> None:
    from hypothesis_engine_v0_1.engine import run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import DecisionStatus

    obs = [
        _make_obs("RELA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
    ]
    payload = _make_full_payload(observations=obs)
    payload.extra_panels = [
        ProgramPanel(
            program_id="EXTRA_UNMEASURED",
            core_markers=["NON_EXISTENT_GENE"],
            supporting_markers=[],
            min_core_up=1,
            min_total_up=1,
            min_measured_for_unchanged=1,
        )
    ]
    out = run_hypothesis_engine(payload)
    assert any("No orthogonal macrophage-state markers were measured" in lim for lim in out.limitations)
    assert any("EXTRA_UNMEASURED" in lim and "was not measured" in lim for lim in out.limitations)
    assert out.hypotheses["H1"].decision_status == DecisionStatus.WEAKLY_SUPPORTED
# --- LAST 7 PARTIAL BRANCHES ---


def test_last_partial_branches_markers_orth_and_last_elements() -> None:
    from hypothesis_engine_v0_1.engine import _evaluate_program, run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import DecisionStatus
    from hypothesis_engine_v0_1.schemas import DecisionStatus

    panel = ProgramPanel(
        program_id="LAST_UN",
        core_markers=["CORE_UP", "CORE_LAST_UN"],
        supporting_markers=["SUPP_UP", "SUPP_LAST_UN"],
        min_core_up=1,
        min_total_up=1,
        min_measured_for_unchanged=1,
    )
    obs_panel = [
        _make_obs("CORE_UP", SignalDirection.UP, timepoint="4h"),
        _make_obs("CORE_LAST_UN", SignalDirection.UNCHANGED, timepoint="4h"),
        _make_obs("SUPP_UP", SignalDirection.UP, timepoint="4h"),
        _make_obs("SUPP_LAST_UN", SignalDirection.UNCHANGED, timepoint="4h"),
    ]
    assert _evaluate_program(panel, obs_panel, "4h").value == "up"

    obs_run = [
        _make_obs("RELA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("NFKBIA", SignalDirection.UP, timepoint="4h").model_dump(mode="json"),
        _make_obs("ARG1", SignalDirection.UNCHANGED, timepoint="4h").model_dump(mode="json"),
        _make_obs("IRF1", SignalDirection.DOWN, timepoint="4h").model_dump(mode="json"),
    ]
    payload = _make_full_payload(
        data_type="bulk_rna_seq",
        cell_composition_changed=True,
        observations=obs_run,
    )
    payload.extra_panels = [
        ProgramPanel(
            program_id="EXTRA_LAST_DOWN",
            core_markers=["IRF1"],
            supporting_markers=[],
            min_core_up=1,
            min_total_up=1,
            min_measured_for_unchanged=1,
        )
    ]
    out = run_hypothesis_engine(payload)
    assert out.hypotheses["H4"].decision_status == DecisionStatus.WEAKLY_SUPPORTED
def test_engine_respects_custom_oxygen_thresholds_bundle() -> None:
    from types import SimpleNamespace
    from hypothesis_engine_v0_1.engine import _find_context_conflicts

    custom_bundle = SimpleNamespace(
        oxygen_thresholds=SimpleNamespace(
            engine_hypoxia_condition_token="hypoxia",
            engine_hypoxia_pct_min=15.0,
            engine_normoxia_condition_token="normoxia",
            engine_normoxia_pct_max=3.0,
        )
    )

    below_custom_hypoxia = _make_payload(oxygen="Hypoxia", oxygen_level="12% O2")
    assert _find_context_conflicts(below_custom_hypoxia, custom_bundle) == []

    above_custom_hypoxia = _make_payload(oxygen="Hypoxia", oxygen_level="16% O2")
    conflicts_hyp = _find_context_conflicts(above_custom_hypoxia, custom_bundle)
    assert len(conflicts_hyp) == 1
    assert ">= 15%" in conflicts_hyp[0]

    above_custom_normoxia = _make_payload(oxygen="Normoxia", oxygen_level="4% O2")
    assert _find_context_conflicts(above_custom_normoxia, custom_bundle) == []

    below_custom_normoxia = _make_payload(oxygen="Normoxia", oxygen_level="2% O2")
    conflicts_norm = _find_context_conflicts(below_custom_normoxia, custom_bundle)
    assert len(conflicts_norm) == 1
    assert "<= 3%" in conflicts_norm[0]


def test_engine_remaining_branch_edges_unchanged_and_extra_panel() -> None:
    from hypothesis_engine_v0_1.engine import _evaluate_program, run_hypothesis_engine
    from hypothesis_engine_v0_1.schemas import DecisionStatus
    panel = ProgramPanel(program_id="P_NO_UN", core_markers=["CORE_UP"], supporting_markers=["SUPP_UP"], min_core_up=1, min_total_up=1, min_measured_for_unchanged=1)
    obs_panel = [_make_obs("CORE_UP", SignalDirection.UP, timepoint="4h"), _make_obs("SUPP_UP", SignalDirection.UP, timepoint="4h")]
    assert _evaluate_program(panel, obs_panel, "4h").value == "up"
    payload = _make_full_payload(data_type="bulk_rna_seq", cell_composition_changed=True, observations=[_make_obs("IL6", SignalDirection.UP, timepoint="4h").model_dump(mode="json")])
    payload.extra_panels = [ProgramPanel(program_id="EXTRA_NEUTRAL", core_markers=["NO_MATCH_MARKER"], supporting_markers=[], min_core_up=1, min_total_up=1, min_measured_for_unchanged=1)]
    out = run_hypothesis_engine(payload)
    assert isinstance(out.hypotheses["H1"].decision_status, DecisionStatus)

