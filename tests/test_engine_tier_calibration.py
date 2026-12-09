from hypothesis_engine_v0_1.engine import _compute_calibration_score, run_hypothesis_engine
from hypothesis_engine_v0_1.evidence_scoring import EvidenceTier
from hypothesis_engine_v0_1.evidence_tier_calibration import (
    REASON_CONTEXT_MISMATCH_CAP,
    REASON_HIGH_EPISTEMIC_UNCERTAINTY_DOWNGRADE,
    REASON_NO_PERTURBATION_CAP,
    REASON_READOUT_MISMATCH_CAP,
)
from hypothesis_engine_v0_1.schemas import (
    BiologicalContext,
    ConditionContext,
    DataStatus,
    DataType,
    EvidenceRecord,
    EvidenceStatus,
    HypothesisEngineInput,
    MeasurementLevel,
    Observation,
    ProgramPanel,
    SignalDirection,
    StudyDesignContext,
    TargetSpec,
)


def _base_payload(**overrides):
    data = {
        "query_id": "q_cal_01",
        "scenario": "IL6_hypoxia_macrophage",
        "target": TargetSpec(entity="IL6", level=MeasurementLevel.MRNA),
        "data_type": DataType.PURIFIED_MACROPHAGE_CULTURE,
        "cell_composition_changed": False,
        "timepoint_known": True,
        "context": BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint="6h",
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
            study_design=StudyDesignContext(
                design="in_vitro",
                control="untreated_control",
                replicates=3,
                batch="b1",
            ),
        ),
        "observations": [
            Observation(
                observation_id="obs_vegfa_up",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_slc2a1_up",
                entity="SLC2A1",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_nfkbia_unchanged",
                entity="NFKBIA",
                assay="rna_seq",
                direction=SignalDirection.UNCHANGED,
            ),
            Observation(
                observation_id="obs_tnfaip3_unchanged",
                entity="TNFAIP3",
                assay="rna_seq",
                direction=SignalDirection.UNCHANGED,
            ),
        ],
        "nfkb_activity_panel": ProgramPanel(
            program_id="NFKB_ACTIVITY",
            panel_name="NF-kB Activity",
            core_markers=["NFKBIA", "TNFAIP3"],
        ),
        "nfkb_target_panel": ProgramPanel(
            program_id="NFKB_TARGET_PROGRAM",
            panel_name="NF-kB Targets",
            core_markers=["NFKBIA", "TNFAIP3"],
        ),
        "hif_panel": ProgramPanel(
            program_id="HIF_PROGRAM",
            panel_name="HIF Program",
            core_markers=["VEGFA", "SLC2A1"],
        ),
        "orthogonal_state_panel": ProgramPanel(
            program_id="ORTHOGONAL_MACROPHAGE_STATE_PROGRAM",
            panel_name="Orthogonal State",
            core_markers=["CD86"],
        ),
    }
    data.update(overrides)
    return HypothesisEngineInput(**data)


def test_calibrated_tier_caps_without_perturbation_and_records_reason():
    out = run_hypothesis_engine(_base_payload())
    h2 = out.hypotheses["H2"]
    assert h2.data_status == DataStatus.COMPATIBLE
    assert h2.calibrated_tier == EvidenceTier.MODERATE
    assert REASON_NO_PERTURBATION_CAP in h2.calibration_reasons


def test_calibrated_tier_with_perturbation_and_supported_evidence():
    payload = _base_payload(
        observations=[
            Observation(
                observation_id="obs_vegfa_up",
                entity="VEGFA",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_slc2a1_up",
                entity="SLC2A1",
                assay="rna_seq",
                direction=SignalDirection.UP,
            ),
            Observation(
                observation_id="obs_nfkbia_unchanged",
                entity="NFKBIA",
                assay="rna_seq",
                direction=SignalDirection.UNCHANGED,
            ),
            Observation(
                observation_id="obs_tnfaip3_unchanged",
                entity="TNFAIP3",
                assay="rna_seq",
                direction=SignalDirection.UNCHANGED,
            ),
            Observation(
                observation_id="obs_perturbation_screen",
                entity="perturbation_control",
                assay="perturbation_screen",
                level=MeasurementLevel.ACTIVITY,
                direction=SignalDirection.UP,
            ),
        ],
        evidence_records=[
            EvidenceRecord(
                evidence_id="EV-1",
                source_id="SRC-1",
                claim_summary="Supports H2 activation under hypoxia",
                curated=True,
                supports_hypothesis_ids=["H2"],
            )
        ],
    )
    out = run_hypothesis_engine(payload)
    assert out.hypotheses["H2"].calibrated_tier == EvidenceTier.HIGH
    assert out.hypotheses["H2"].calibration_reasons == []


def test_calibrated_tier_handles_mismatch_uncertainty_and_abstention():
    payload = _base_payload(
        cell_composition_changed=None,
        data_type=DataType.BULK_RNA_SEQ,
        timepoint_known=False,
        context=BiologicalContext(
            organism="Homo sapiens",
            tissue="blood",
            cell_type="macrophage",
            cell_subtype="M0",
            timepoint=None,
            condition=ConditionContext(
                oxygen="Hypoxia",
                oxygen_level="hypoxia_1pct",
                duration="6h",
                stimulus="LPS",
            ),
        ),
    )
    out = run_hypothesis_engine(payload)
    assert out.hypotheses["H2"].calibrated_tier == EvidenceTier.LOW
    assert out.hypotheses["H2"].calibration_reasons == []

    abstaining = run_hypothesis_engine(
        _base_payload(
            context=BiologicalContext(
                organism="",
                tissue="blood",
                cell_type="macrophage",
                cell_subtype="M0",
                timepoint="6h",
                condition=ConditionContext(
                    oxygen="Hypoxia",
                    oxygen_level="hypoxia_1pct",
                    duration="6h",
                    stimulus="LPS",
                ),
            )
        )
    )
    assert abstaining.hypotheses["H2"].calibrated_tier == EvidenceTier.LOW
    assert abstaining.hypotheses["H2"].calibration_reasons == []


def test_compute_calibration_score_evidence_fallbacks():
    assert _compute_calibration_score(DataStatus.NOT_ASSESSED, EvidenceStatus.SUPPORTED, 0, 0, False) == 0.85
    assert _compute_calibration_score(DataStatus.NOT_ASSESSED, EvidenceStatus.PLAUSIBLE, 0, 0, False) == 0.55
    assert _compute_calibration_score(DataStatus.NOT_ASSESSED, EvidenceStatus.CONTRADICTED, 0, 0, False) == 0.15
    assert _compute_calibration_score(DataStatus.NOT_ASSESSED, EvidenceStatus.NOT_ASSESSED, 0, 1, True) == 0.0
    assert _compute_calibration_score("other_status", EvidenceStatus.NOT_ASSESSED, 0, 0, False) == 0.0
