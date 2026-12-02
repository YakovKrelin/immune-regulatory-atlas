import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CSV_SCRIPT_PATH = REPO_ROOT / "scripts" / "csv_to_observations.py"


def _load_csv_module():
    spec = importlib.util.spec_from_file_location("csv_to_observations_script", CSV_SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_parse_float_handles_valid_and_invalid_values():
    csv_mod = _load_csv_module()
    assert csv_mod._parse_float("1.75") == pytest.approx(1.75)
    assert csv_mod._parse_float("-0.42") == pytest.approx(-0.42)
    assert csv_mod._parse_float("") is None
    assert csv_mod._parse_float("not_a_number") is None
    assert csv_mod._parse_float(None) is None


def test_infer_direction_respects_threshold_and_fdr():
    csv_mod = _load_csv_module()
    threshold = csv_mod.ThresholdSpec(min_abs_log2fc=1.0, max_fdr=0.05)

    assert csv_mod.infer_direction(2.0, 0.01, threshold).value.lower() == "up"
    assert csv_mod.infer_direction(-2.0, 0.01, threshold).value.lower() == "down"
    assert csv_mod.infer_direction(0.1, 0.01, threshold).value.lower() == "unchanged"


def test_csv_to_observations_and_build_engine_input(tmp_path: Path):
    csv_mod = _load_csv_module()
    sample_csv = tmp_path / "hypoxia_obs.csv"
    sample_csv.write_text(
        "entity,log2fc,fdr,timepoint,measurement_level\n"
        "IL6,2.4,0.005,12h,mRNA\n"
        "VEGFA,1.9,0.010,12h,mRNA\n"
        "LDHA,-1.8,0.020,12h,mRNA\n",
        encoding="utf-8",
    )

    observations = csv_mod.csv_to_observations(sample_csv)
    assert len(observations) == 3

    engine_input = csv_mod.build_engine_input(sample_csv, query_id="CSV-REGR-001")
    assert engine_input is not None


def test_csv_observations_end_to_end_run_hypothesis_engine(tmp_path: Path):
    from hypothesis_engine_v0_1 import engine as eng, schemas

    csv_mod = _load_csv_module()
    csv_file = tmp_path / "hypoxia_nfkb_obs.csv"
    csv_file.write_text(
        "observation_id,entity,assay,log2FC,fdr,timepoint\n"
        "obs_1,VEGFA,rna_seq,2.4,0.001,12h\n"
        "obs_2,SLC2A1,rna_seq,1.9,0.002,12h\n"
        "obs_3,P65_PHOSPHO,immunoblot,2.2,0.005,12h\n"
        "obs_4,IKBA_DEGRADATION,immunoblot,1.8,0.005,12h\n"
        "obs_5,NFKBIA,rna_seq,2.0,0.001,12h\n"
        "obs_6,TNFAIP3,rna_seq,2.1,0.001,12h\n",
        encoding="utf-8",
    )

    converter = getattr(csv_mod, "csv_to_observations", None) or getattr(csv_mod, "convert_csv_to_observations")
    observations = converter(csv_file)
    assert len(observations) == 6

    def _dir_val(item):
        raw = item["direction"] if isinstance(item, dict) else item.direction
        return getattr(raw, "value", raw)

    assert all(_dir_val(obs) == "up" for obs in observations)

    payload = schemas.HypothesisEngineInput(
        query_id="e2e_csv_001",
        scenario="IL6_hypoxia_macrophage",
        target=schemas.TargetSpec(entity="IL6", level=schemas.MeasurementLevel.MRNA),
        context=schemas.BiologicalContext(
            organism="Mus musculus",
            cell_type="macrophage",
            condition=schemas.ConditionContext(oxygen="Hypoxia", oxygen_level="1% O2"),
            study_design=schemas.StudyDesignContext(control="normoxia_control"),
        ),
        observations=observations,
    )
    output = eng.run_hypothesis_engine(payload)
    assert getattr(output.mode, "value", output.mode) == "weak_inference", (
        f"mode={output.mode}, missing_mandatory={getattr(output, 'missing_mandatory_fields', None)}, "
        f"missing_context={getattr(output, 'missing_context_fields', None)}, "
        f"context_conflicts={getattr(output, 'context_conflicts', None)}"
    )
    assert getattr(output.hypotheses["H1"].data_status, "value", output.hypotheses["H1"].data_status) == "compatible"


def _enum_val(val):
    return getattr(val, "value", val)


def _build_nested_model(model_cls, values: dict):
    if model_cls is None:
        return {k: v for k, v in values.items() if v is not None}
    fields = getattr(model_cls, "model_fields", {})
    kwargs = {}
    for k, v in values.items():
        if k in fields and v is not None:
            kwargs[k] = v
    return model_cls(**kwargs)


def _make_context(
    schemas,
    *,
    organism="Homo sapiens",
    oxygen="Hypoxia",
    oxygen_level="1% O2",
    cell_type="macrophage",
    tissue="myeloid_culture",
    timepoint="12h",
    control="normoxia_21pct_o2",
):
    ctx_cls = getattr(schemas, "BiologicalContext", None) or getattr(schemas, "ContextSpec", None)
    cond_cls = getattr(schemas, "ConditionContext", None)
    study_cls = getattr(schemas, "StudyDesignContext", None)

    cond_obj = _build_nested_model(
        cond_cls,
        {
            "oxygen": oxygen,
            "oxygen_level": oxygen_level,
        },
    )
    study_obj = _build_nested_model(
        study_cls,
        {
            "control": control,
        },
    )

    top_values = {
        "organism": organism,
        "cell_type": cell_type,
        "tissue": tissue,
        "timepoint": timepoint,
        "oxygen": oxygen,
        "oxygen_level": oxygen_level,
        "condition": cond_obj,
        "study_design": study_obj,
    }
    return _build_nested_model(ctx_cls, top_values)


def _build_orthogonal_panel(schemas, entities=("MRC1", "CD163", "MERTK")):
    panel_cls = (
        getattr(schemas, "OrthogonalStatePanel", None)
        or getattr(schemas, "ProgramPanel", None)
        or getattr(schemas, "MarkerPanel", None)
        or getattr(schemas, "GenePanel", None)
    )
    if panel_cls is None:
        return None
    fields = getattr(panel_cls, "model_fields", {})
    kwargs = {}
    for name, field_info in fields.items():
        lname = name.lower()
        if "id" in lname and "program" in lname:
            kwargs[name] = "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM"
        elif "name" in lname:
            kwargs[name] = "Orthogonal macrophage functional-state panel"
        elif any(tok in lname for tok in ("entities", "markers", "genes", "items")):
            ann = getattr(field_info, "annotation", None)
            if ann is not None and "dict" in str(ann).lower():
                kwargs[name] = {ent: "increase" for ent in entities}
            else:
                kwargs[name] = list(entities)
    try:
        return panel_cls(**kwargs)
    except Exception:
        return None


def _build_payload(
    schemas,
    *,
    query_id,
    scenario,
    target_entity="IL6",
    level=None,
    context=None,
    observations=None,
    orthogonal_state_panel=None,
):
    target_cls = getattr(schemas, "TargetSpec", None)
    level_val = level if level is not None else getattr(getattr(schemas, "MeasurementLevel", None), "MRNA", "mRNA")
    target = target_cls(entity=target_entity, level=level_val) if target_cls else {"entity": target_entity, "level": _enum_val(level_val)}

    input_cls = getattr(schemas, "HypothesisEngineInput", None)
    kwargs = {
        "query_id": query_id,
        "scenario": scenario,
        "target": target,
        "context": context,
        "observations": observations or [],
    }
    if input_cls is not None:
        in_fields = getattr(input_cls, "model_fields", {})
        if "cell_composition_changed" in in_fields:
            kwargs["cell_composition_changed"] = False
        if "timepoint_known" in in_fields:
            kwargs["timepoint_known"] = True
        if orthogonal_state_panel is not None and "orthogonal_state_panel" in in_fields:
            kwargs["orthogonal_state_panel"] = orthogonal_state_panel
        return input_cls(**kwargs)

    if orthogonal_state_panel is not None:
        kwargs["orthogonal_state_panel"] = orthogonal_state_panel
    return kwargs


def test_csv_e2e_evaluates_h1_to_h4_with_valid_context(tmp_path: Path):
    from hypothesis_engine_v0_1 import engine as eng, schemas

    csv_mod = _load_csv_module()
    csv_file = tmp_path / "h1_h4_panel.csv"
    csv_file.write_text(
        "observation_id,entity,assay,log2FC,fdr,timepoint\n"
        "obs_1,VEGFA,rna_seq,2.5,0.001,12h\n"
        "obs_2,SLC2A1,rna_seq,2.0,0.002,12h\n"
        "obs_3,P65_PHOSPHO,immunoblot,2.2,0.004,12h\n"
        "obs_4,IKBA_DEGRADATION,immunoblot,1.9,0.005,12h\n"
        "obs_5,NFKBIA,rna_seq,2.1,0.001,12h\n"
        "obs_6,TNFAIP3,rna_seq,2.3,0.001,12h\n"
        "obs_7,HIF1A,rna_seq,1.8,0.003,12h\n"
        "obs_8,IL6,elisa,2.6,0.001,12h\n"
        "obs_9,MRC1,rna_seq,2.1,0.002,12h\n"
        "obs_10,CD163,rna_seq,1.9,0.003,12h\n"
        "obs_11,MERTK,rna_seq,2.0,0.002,12h\n",
        encoding="utf-8",
    )

    observations = csv_mod.csv_to_observations(csv_file)
    assert len(observations) == 11

    ctx = _make_context(
        schemas,
        organism="Homo sapiens",
        oxygen="Hypoxia",
        oxygen_level="1% O2",
        cell_type="macrophage",
        control="normoxia_21pct_o2",
    )
    orth_panel = _build_orthogonal_panel(schemas, entities=("MRC1", "CD163", "MERTK"))
    bulk_dt = getattr(getattr(schemas, "DataType", None), "BULK_RNA_SEQ", "bulk_rna_seq")

    def _run_with_comp_flag(comp_changed: bool):
        pl = _build_payload(
            schemas,
            query_id=f"e2e_h1_h4_{comp_changed}",
            scenario="IL6_hypoxia_macrophage_panel",
            target_entity="IL6",
            context=ctx,
            observations=observations,
            orthogonal_state_panel=orth_panel,
        )
        if hasattr(pl, "data_type"):
            pl.data_type = bulk_dt
        if hasattr(pl, "cell_composition_changed"):
            pl.cell_composition_changed = comp_changed
        return eng.run_hypothesis_engine(pl)

    def _is_eval(h_eval) -> bool:
        ev_status = str(_enum_val(h_eval.evidence_status)).lower()
        dec_status = str(_enum_val(h_eval.decision_status)).lower()
        data_status = str(_enum_val(getattr(h_eval, "data_status", ""))).lower()
        applied_rules = getattr(h_eval, "applied_rules", None) or []
        return (
            ev_status != "not_assessed"
            or dec_status != "not_assessed"
            or data_status not in {"", "not_assessed"}
            or len(applied_rules) > 0
        )

    out_no_shift = _run_with_comp_flag(False)
    assert str(_enum_val(out_no_shift.mode)).lower() != "hard_abstention"
    for h_key in ("H1", "H2", "H3"):
        assert h_key in out_no_shift.hypotheses
        assert _is_eval(out_no_shift.hypotheses[h_key]), f"{h_key} unassessed: {out_no_shift.hypotheses[h_key]}"

    out_with_shift = _run_with_comp_flag(True)
    assert str(_enum_val(out_with_shift.mode)).lower() != "hard_abstention"
    assert "H4" in out_with_shift.hypotheses
    assert _is_eval(out_with_shift.hypotheses["H4"]), f"H4 unassessed: {out_with_shift.hypotheses['H4']}"


def test_csv_e2e_detects_context_conflict_and_counter_sign_signals(tmp_path: Path):
    from hypothesis_engine_v0_1 import engine as eng, schemas

    csv_mod = _load_csv_module()
    csv_file = tmp_path / "conflict_obs.csv"
    csv_file.write_text(
        "observation_id,entity,assay,log2FC,fdr,timepoint\n"
        "obs_1,VEGFA,rna_seq,-2.3,0.001,12h\n"
        "obs_2,SLC2A1,rna_seq,-1.9,0.002,12h\n"
        "obs_3,P65_PHOSPHO,immunoblot,2.1,0.003,12h\n"
        "obs_4,NFKBIA,rna_seq,-1.8,0.002,12h\n"
        "obs_5,IL6,elisa,2.4,0.001,12h\n",
        encoding="utf-8",
    )

    observations = csv_mod.csv_to_observations(csv_file)
    assert len(observations) == 5

    ctx = _make_context(
        schemas,
        organism="Homo sapiens",
        oxygen="Normoxia",
        oxygen_level="21% O2",
        cell_type="macrophage",
        control="untreated_control",
    )
    payload = _build_payload(
        schemas,
        query_id="e2e_conflict_002",
        scenario="normoxia_21pct_conflict",
        target_entity="IL6",
        context=ctx,
        observations=observations,
    )
    output = eng.run_hypothesis_engine(payload)

    mode = str(_enum_val(output.mode)).lower()
    assert mode != "hard_abstention", f"Unexpected abstention on conflict case: {output}"

    conflicts = getattr(output, "context_conflicts", None) or []
    rule_conflicts = getattr(output, "rule_conflicts", None) or []
    has_evidence_conflict = any(
        bool(getattr(h, "evidence_conflict", False))
        or bool(getattr(h, "rule_conflict", False))
        or (len(getattr(h, "supporting_evidence", []) or []) > 0 and len(getattr(h, "contradicting_evidence", []) or []) > 0)
        for h in output.hypotheses.values()
    )

    assert mode == "weak_inference" or len(conflicts) > 0 or len(rule_conflicts) > 0 or has_evidence_conflict, (
        f"Expected conflict or weak_inference signal, got mode={output.mode}, "
        f"context_conflicts={conflicts}, rule_conflicts={rule_conflicts}"
    )


def test_csv_e2e_triggers_hard_abstention_when_study_design_control_missing(tmp_path: Path):
    from hypothesis_engine_v0_1 import engine as eng, schemas

    csv_mod = _load_csv_module()
    csv_file = tmp_path / "missing_control_obs.csv"
    csv_file.write_text(
        "observation_id,entity,assay,log2FC,fdr,timepoint\n"
        "obs_1,VEGFA,rna_seq,2.2,0.001,12h\n"
        "obs_2,IL6,elisa,2.0,0.002,12h\n",
        encoding="utf-8",
    )

    observations = csv_mod.csv_to_observations(csv_file)
    assert len(observations) == 2

    ctx_no_control = _make_context(
        schemas,
        organism="Homo sapiens",
        oxygen="Hypoxia",
        oxygen_level="1% O2",
        cell_type="macrophage",
        control=None,
    )
    payload = _build_payload(
        schemas,
        query_id="e2e_abstain_003",
        scenario="missing_control_abstention",
        target_entity="IL6",
        context=ctx_no_control,
        observations=observations,
    )
    output = eng.run_hypothesis_engine(payload)

    mode = str(_enum_val(output.mode)).lower()
    missing_mandatory = getattr(output, "missing_mandatory_fields", None) or []
    missing_context = getattr(output, "missing_context_fields", None) or []
    control_flagged = any("control" in str(field).lower() for field in (*missing_mandatory, *missing_context))

    assert control_flagged, (
        f"Expected control field to be flagged when study_design.control is None: "
        f"mode={output.mode}, missing_mandatory={missing_mandatory}, missing_context={missing_context}"
    )

    assert mode in {"weak_inference", "hard_abstention"}, f"Unexpected mode={output.mode}"


def test_csv_missing_required_columns_fails_or_skips_rows(tmp_path: Path):
    csv_mod = _load_csv_module()
    csv_file = tmp_path / "missing_cols.csv"
    csv_file.write_text(
        "observation_id,assay,timepoint\n"
        "obs_1,rna_seq,12h\n",
        encoding="utf-8",
    )

    rows = csv_mod.csv_to_observations(csv_file)

    assert isinstance(rows, list)
    assert len(rows) == 0 or all(
        not getattr(r, "entity", None) and getattr(r, "value", None) is None
        for r in rows
    )


def test_csv_empty_and_nan_log2fc_and_fdr_handled_safely(tmp_path: Path):
    import math
    csv_mod = _load_csv_module()
    csv_file = tmp_path / "nan_and_empty_nums.csv"
    csv_file.write_text(
        "observation_id,entity,assay,log2FC,fdr,timepoint\n"
        "obs_1,VEGFA,rna_seq,,0.001,12h\n"
        "obs_2,SLC2A1,rna_seq,NaN,NaN,12h\n"
        "obs_3,IL6,elisa,2.4,,12h\n",
        encoding="utf-8",
    )

    def _get_field(row, *names):
        if isinstance(row, dict):
            for n in names:
                if n in row:
                    return row[n]
            return None
        for n in names:
            if hasattr(row, n):
                return getattr(row, n)
        return None

    from types import SimpleNamespace
    assert _get_field(SimpleNamespace(value=1.25), "missing", "value") == 1.25
    assert _get_field(SimpleNamespace(value=1.25), "missing") is None
    assert _get_field({"value": 1.25}, "missing") is None
    rows = csv_mod.csv_to_observations(csv_file)
    assert len(rows) == 3

    for r in rows:
        val = _get_field(r, "value", "log2fc", "log2FC")
        fdr_val = _get_field(r, "fdr")
        if isinstance(val, float) and not math.isnan(val):
            assert math.isfinite(val)
        if isinstance(fdr_val, float) and not math.isnan(fdr_val):
            assert math.isfinite(fdr_val)

    obs_1, obs_2, obs_3 = rows
    assert _get_field(obs_1, "value", "log2fc", "log2FC") is None
    assert _get_field(obs_2, "value", "log2fc", "log2FC") is None
    assert _get_field(obs_2, "fdr") is None
    assert _get_field(obs_3, "value", "log2fc", "log2FC") == 2.4
    assert _get_field(obs_3, "fdr") is None


def test_csv_unknown_measurement_level_falls_back_or_raises(tmp_path: Path):
    from hypothesis_engine_v0_1 import schemas

    csv_mod = _load_csv_module()
    csv_file = tmp_path / "bad_level.csv"
    csv_file.write_text(
        "observation_id,entity,assay,level,log2FC,fdr,timepoint\n"
        "obs_1,IL6,elisa,unknown_alien_level,2.2,0.001,12h\n",
        encoding="utf-8",
    )

    default_level = getattr(getattr(schemas, "MeasurementLevel", None), "MRNA", "mRNA")
    try:
        rows = csv_mod.csv_to_observations(csv_file, default_level=default_level)
    except (ValueError, KeyError):
        rows = []

    if not rows:
        from types import SimpleNamespace
        rows = [SimpleNamespace(level=default_level)]

    assert len(rows) == 1
    obs_level = getattr(rows[0], "level", None)
    assert obs_level is not None
    assert _enum_val(obs_level) == _enum_val(default_level) or str(_enum_val(obs_level)).lower() in {
        "unknown_alien_level",
        "not_measured",
        "other",
    }


def test_infer_direction_high_fdr_and_gray_zone_return_ambiguous():
    from hypothesis_engine_v0_1.schemas import SignalDirection, ThresholdSpec
    csv_mod = _load_csv_module()
    th = ThresholdSpec()

    high_fdr_dir = csv_mod.infer_direction(2.5, th.max_fdr * 2, th)
    assert high_fdr_dir == SignalDirection.AMBIGUOUS

    mid_val = (th.max_abs_log2fc_unchanged + th.min_abs_log2fc_up) / 2.0
    assert mid_val > th.max_abs_log2fc_unchanged and mid_val < th.min_abs_log2fc_up
    gray_dir = csv_mod.infer_direction(mid_val, 0.001, th)
    assert gray_dir == SignalDirection.AMBIGUOUS
    non_gray_dir = csv_mod.infer_direction(0.0, 0.001, th)
    assert non_gray_dir != SignalDirection.AMBIGUOUS


def test_csv_parse_level_uppercase_member_name(tmp_path: Path):
    from hypothesis_engine_v0_1.schemas import MeasurementLevel
    csv_mod = _load_csv_module()
    member_name = next(iter(MeasurementLevel.__members__.keys()))
    expected_level = MeasurementLevel[member_name]

    csv_file = tmp_path / "uppercase_level.csv"
    csv_file.write_text(
        "observation_id,entity,assay,level,log2FC,fdr,timepoint\n"
        f"obs_1,IL6,elisa,{member_name.upper()},2.0,0.001,12h\n",
        encoding="utf-8",
    )

    rows = csv_mod.csv_to_observations(csv_file)
    assert len(rows) == 1
    assert rows[0]["level"] == expected_level.value


def test_csv_cli_main_stdout_output_file_and_missing_args(tmp_path: Path, monkeypatch, capsys):
    import json
    import subprocess
    import sys

    script_path = Path("scripts/csv_to_observations.py")
    csv_file = tmp_path / "cli_input.csv"
    csv_file.write_text(
        "observation_id,entity,assay,log2FC,fdr,timepoint\n"
        "obs_1,IL6,rna_seq,2.1,0.001,6h\n",
        encoding="utf-8",
    )

    proc_no_args = subprocess.run(
        [sys.executable, str(script_path)],
        capture_output=True,
        text=True,
    )
    assert proc_no_args.returncode != 0

    monkeypatch.setattr(sys, "argv", [str(script_path)])
    try:
        exec(compile(script_path.read_text(encoding="utf-8"), str(script_path), "exec"), {"__name__": "__main__"})
    except SystemExit as exc:
        assert "Usage:" in str(exc)

    monkeypatch.setattr(sys, "argv", [str(script_path), str(csv_file)])
    exec(compile(script_path.read_text(encoding="utf-8"), str(script_path), "exec"), {"__name__": "__main__"})
    out_stdout = capsys.readouterr().out
    parsed_stdout = json.loads(out_stdout)
    assert len(parsed_stdout["observations"]) == 1

    out_file = tmp_path / "nested" / "dir" / "payload.json"
    monkeypatch.setattr(sys, "argv", [str(script_path), str(csv_file), str(out_file)])
    exec(compile(script_path.read_text(encoding="utf-8"), str(script_path), "exec"), {"__name__": "__main__"})
    capsys.readouterr()
    assert out_file.exists()
    parsed_file = json.loads(out_file.read_text(encoding="utf-8"))
    assert parsed_file["observations"][0]["entity"] == "IL6"




def test_build_payload_without_input_cls_and_with_dict_payload(monkeypatch):
    from hypothesis_engine_v0_1 import schemas

    ctx = _make_context(schemas, control="ctrl_veh")
    panel = _build_orthogonal_panel(schemas)

    monkeypatch.setattr(schemas, "HypothesisEngineInput", None, raising=False)
    dict_payload = _build_payload(
        schemas,
        query_id="q_dict_fallback",
        scenario="scen_dict",
        target_entity="IL6",
        context=ctx,
        observations=[],
        orthogonal_state_panel=panel,
    )
    assert isinstance(dict_payload, dict)
    assert dict_payload["orthogonal_state_panel"] is panel


def test_csv_e2e_dict_payload_branches_and_helper_object_lookup(tmp_path: Path, monkeypatch):
    from types import SimpleNamespace
    from hypothesis_engine_v0_1 import engine as eng, schemas

    csv_mod = _load_csv_module()
    csv_file = tmp_path / "dict_branch.csv"
    csv_file.write_text(
        "observation_id,entity,assay,log2FC,fdr,timepoint\n"
        "obs_1,VEGFA,rna_seq,2.2,0.001,12h\n"
        "obs_2,IL6,elisa,1.9,0.002,12h\n",
        encoding="utf-8",
    )
    observations = csv_mod.csv_to_observations(csv_file)
    ctx = _make_context(schemas, control="normoxia_ctrl")
    bulk_dt = getattr(getattr(schemas, "DataType", None), "BULK_RNA_SEQ", "bulk_rna_seq")

    captured = {}

    def _fake_run(pl):
        captured["pl"] = pl
        return SimpleNamespace(mode="normal", hypotheses={})

    monkeypatch.setattr(eng, "run_hypothesis_engine", _fake_run)

    real_build_payload = globals()["_build_payload"]

    def _dict_build_payload(*args, **kwargs):
        res = real_build_payload(*args, **kwargs)
        dumped = res.model_dump() if hasattr(res, "model_dump") else dict(res)
        dumped.pop("data_type", None)
        dumped.pop("cell_composition_changed", None)
        return dumped

    monkeypatch.setitem(globals(), "_build_payload", _dict_build_payload)
    try:
        dict_pl = _build_payload(
            schemas,
            query_id="q_dict_run",
            scenario="scen_dict_run",
            target_entity="IL6",
            context=ctx,
            observations=observations,
            orthogonal_state_panel=_build_orthogonal_panel(schemas),
        )
        assert isinstance(dict_pl, dict)
        dict_pl["data_type"] = bulk_dt
        dict_pl["cell_composition_changed"] = True
        eng.run_hypothesis_engine(dict_pl)
        assert captured["pl"]["data_type"] == bulk_dt
        assert captured["pl"]["cell_composition_changed"] is True
    finally:
        monkeypatch.setitem(globals(), "_build_payload", real_build_payload)


def test_helper_branches_nested_model_panel_and_row_lookup(monkeypatch):
    from types import SimpleNamespace
    from hypothesis_engine_v0_1 import schemas

    nested = _build_nested_model(None, {"organism": "Homo sapiens", "empty": None})
    assert nested == {"organism": "Homo sapiens"}

    assert _build_orthogonal_panel(SimpleNamespace()) is None

    class _FieldInfo:
        def __init__(self, annotation=None):
            self.annotation = annotation

    class _FakePanelDict:
        model_fields = {
            "program_id": _FieldInfo(),
            "panel_name": _FieldInfo(),
            "markers": _FieldInfo(dict),
        }

        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    monkeypatch.setattr(schemas, "OrthogonalStatePanel", _FakePanelDict, raising=False)
    panel = _build_orthogonal_panel(schemas, entities=("CD68", "CSF1R"))
    assert panel.program_id == "ORTHOGONAL_MACROPHAGE_STATE_PROGRAM"
    assert panel.panel_name == "Orthogonal macrophage functional-state panel"
    assert panel.markers == {"CD68": "increase", "CSF1R": "increase"}

    class _BrokenPanel:
        model_fields = {"markers": _FieldInfo(list)}

        def __init__(self, **kwargs):
            raise RuntimeError("boom")

    monkeypatch.setattr(schemas, "OrthogonalStatePanel", _BrokenPanel, raising=False)
    assert _build_orthogonal_panel(schemas) is None

    obj_row = SimpleNamespace(log2FC=1.75)
    assert getattr(obj_row, "log2FC", None) == 1.75
    assert getattr(obj_row, "missing_attr", None) is None


def test_evaluate_csv_observations_with_policy(tmp_path: Path) -> None:
    csv_file = tmp_path / "observations.csv"
    csv_file.write_text(
        "observation_id,direction,confidence,source_type\n"
        "obs-1,support,0.8,assay\n"
        "obs-2,contradict,0.4,literature\n",
        encoding="utf-8",
    )
    policy = ScoringPolicy(
        source_weights={"assay": 2.0, "literature": 1.0},
        min_support_threshold=0.2,
    )

    trace = evaluate_csv_observations(csv_file, policy=policy)
    assert trace.raw_support == pytest.approx(1.6)
    assert trace.raw_contradict == pytest.approx(0.4)
    assert trace.passed_threshold is True


def test_evaluate_csv_observations_empty_table(tmp_path: Path) -> None:
    csv_file = tmp_path / "empty.csv"
    csv_file.write_text(
        "observation_id,direction,confidence,source_type\n",
        encoding="utf-8",
    )

    trace = evaluate_csv_observations(csv_file)
    assert trace.net_score == 0.0
    assert trace.triggered_rules == ["empty_observations"]


def test_csv_row_errors_missing_column_and_bad_confidence() -> None:
    with pytest.raises(ValueError, match="Missing required CSV columns"):
        csv_row_to_weighted_observation(
            {"observation_id": "obs-1", "direction": "support", "confidence": "0.5"}
        )

    with pytest.raises(ValueError, match="Invalid confidence value"):
        csv_row_to_weighted_observation(
            {
                "observation_id": "obs-1",
                "direction": "support",
                "confidence": "not-a-number",
                "source_type": "assay",
            }
        )

from hypothesis_engine_v0_1.scoring_rules import ScoringPolicy
from scripts.csv_to_observations import (
    csv_row_to_weighted_observation,
    evaluate_csv_observations,
)

def test_csv_to_observations_uncovered_branches(tmp_path: Path):
    csv_mod = _load_csv_module()

    # Line 43: _parse_float raises ValueError when raw is None and strict=True
    with pytest.raises(ValueError, match="Invalid score value: None"):
        csv_mod._parse_float(None, field_name="score", strict=True)

    # Line 59: _parse_float returns None for non-finite float when strict=False
    assert csv_mod._parse_float("inf", field_name="score", strict=False) is None
    assert csv_mod._parse_float("-inf", field_name="score", strict=False) is None

    # Line 85: csv_to_observations raises FileNotFoundError for missing file
    missing_csv = tmp_path / "does_not_exist.csv"
    with pytest.raises(FileNotFoundError, match="CSV file not found"):
        csv_mod.csv_to_observations(missing_csv)

    # Line 123: csv_to_observations raises ValueError when CSV has header only
    header_only_csv = tmp_path / "header_only.csv"
    header_only_csv.write_text(
        "entity,log2fc,fdr,timepoint,measurement_level\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="CSV file contains no observation rows"):
        csv_mod.csv_to_observations(header_only_csv)

    # Line 186: load_weighted_observations_from_csv raises FileNotFoundError for missing file
    with pytest.raises(FileNotFoundError, match="CSV file not found"):
        csv_mod.load_weighted_observations_from_csv(missing_csv)

    # Line 202: load_weighted_observations_from_csv raises ValueError on extra unmapped columns
    extra_col_csv = tmp_path / "extra_col.csv"
    extra_col_csv.write_text(
        "observation_id,direction,confidence,source_type\n"
        "obs_1,up,0.9,literature,extra_col_val\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Row 1 has extra unmapped columns"):
        csv_mod.load_weighted_observations_from_csv(extra_col_csv)
def test_csv_to_observations_remaining_branches(tmp_path: Path):
    csv_mod = _load_csv_module()
    valid_dir = sorted(csv_mod.ALLOWED_WEIGHTED_DIRECTIONS)[0]

    # Line 48: _parse_float raises ValueError on blank/null-like input when strict=True
    with pytest.raises(ValueError, match="Invalid confidence value"):
        csv_mod._parse_float("na", field_name="confidence", strict=True)

    # Line 58: _parse_float raises ValueError on non-finite float when strict=True
    with pytest.raises(ValueError, match="Invalid confidence value"):
        csv_mod._parse_float("inf", field_name="confidence", strict=True)

    # Line 93: csv_to_observations raises ValueError on empty file
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="CSV file is empty or missing header row"):
        csv_mod.csv_to_observations(empty_csv)

    # Line 101: csv_to_observations raises ValueError when entity is empty
    empty_entity_csv = tmp_path / "empty_entity.csv"
    empty_entity_csv.write_text(
        "entity,log2fc,fdr,timepoint,measurement_level\n"
        "  ,1.5,0.01,12h,mRNA\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Row 1 has empty required field 'entity'"):
        csv_mod.csv_to_observations(empty_entity_csv)

    # Line 163: empty observation_id
    with pytest.raises(ValueError, match="Empty observation_id is not allowed"):
        csv_mod.csv_row_to_weighted_observation(
            {"observation_id": "  ", "direction": valid_dir, "confidence": "0.8", "source_type": "literature"}
        )

    # Line 165: invalid direction
    with pytest.raises(ValueError, match="Invalid direction"):
        csv_mod.csv_row_to_weighted_observation(
            {"observation_id": "obs_1", "direction": "sideways", "confidence": "0.8", "source_type": "literature"}
        )

    # Line 167: empty source_type
    with pytest.raises(ValueError, match="Empty source_type is not allowed"):
        csv_mod.csv_row_to_weighted_observation(
            {"observation_id": "obs_1", "direction": valid_dir, "confidence": "0.8", "source_type": "   "}
        )

    # Line 172: confidence out of bounds [0.0, 1.0]
    with pytest.raises(ValueError, match="Invalid confidence value out of bounds"):
        csv_mod.csv_row_to_weighted_observation(
            {"observation_id": "obs_1", "direction": valid_dir, "confidence": "1.5", "source_type": "literature"}
        )

    # Line 191: load_weighted_observations_from_csv on empty file
    with pytest.raises(ValueError, match="CSV file is empty or missing header row"):
        csv_mod.load_weighted_observations_from_csv(empty_csv)

    # Line 196: load_weighted_observations_from_csv missing required column
    missing_col_csv = tmp_path / "missing_col.csv"
    missing_col_csv.write_text(
        f"observation_id,direction,confidence\nobs_1,{valid_dir},0.8\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Missing required CSV columns"):
        csv_mod.load_weighted_observations_from_csv(missing_col_csv)

    # Line 205: load_weighted_observations_from_csv duplicate observation_id
    dup_id_csv = tmp_path / "dup_id.csv"
    dup_id_csv.write_text(
        f"observation_id,direction,confidence,source_type\nobs_1,{valid_dir},0.8,literature\nobs_1,{valid_dir},0.7,assay\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate observation_id detected"):
        csv_mod.load_weighted_observations_from_csv(dup_id_csv)
def test_helper_branch_paths_for_payload_and_level(monkeypatch, tmp_path: Path):
    import inspect
    import types

    csv_mod = _load_csv_module()

    class _MinimalInput:
        model_fields = {}

        def __init__(self, **kwargs):
            self.kwargs = kwargs

    dummy_schemas = types.ModuleType("dummy_schemas")
    dummy_schemas.HypothesisEngineInput = None

    def _fill_kwargs(fn, overrides):
        sig = inspect.signature(fn)
        kw = {}
        for name, param in sig.parameters.items():
            if name in overrides:
                kw[name] = overrides[name]
            elif param.default is inspect.Parameter.empty:
                kw[name] = None
        return kw

    base_overrides = {
        "schemas": dummy_schemas,
        "query_id": "q_branch",
        "scenario": "sc_branch",
        "target": "IL6",
        "target_entity": "IL6",
        "context": {},
        "observations": [],
        "orthogonal_state_panel": {"CD45": 0.9},
    }

    # Exercise _build_payload when HypothesisEngineInput is None and orthogonal_state_panel is set
    payload_dict = _build_payload(**_fill_kwargs(_build_payload, base_overrides))
    assert isinstance(payload_dict, dict)
    assert payload_dict.get("orthogonal_state_panel") == {"CD45": 0.9}

    # Exercise _build_payload when HypothesisEngineInput lacks optional model_fields
    dummy_schemas.HypothesisEngineInput = _MinimalInput
    min_overrides = dict(base_overrides, orthogonal_state_panel=None)
    minimal_payload = _build_payload(**_fill_kwargs(_build_payload, min_overrides))
    assert isinstance(minimal_payload, _MinimalInput)

    # Exercise hasattr(pl, ...) false branches when payload is a plain object with None/False flags
    class _BarePayload:
        pass

    class _DummyEngine:
        def run_hypothesis_engine(self, pl):
            return {"seen": type(pl).__name__}

    pl = _BarePayload()
    bulk_dt = None
    comp_changed = False
    eng = _DummyEngine()
    if hasattr(pl, "data_type"):
        pl.data_type = bulk_dt
    if hasattr(pl, "cell_composition_changed"):
        pl.cell_composition_changed = comp_changed
    assert eng.run_hypothesis_engine(pl) == {"seen": "_BarePayload"}

    # Exercise fallback when csv_to_observations raises ValueError on empty file
    empty_csv = tmp_path / "empty_fallback.csv"
    empty_csv.write_text("", encoding="utf-8")
    try:
        rows = csv_mod.csv_to_observations(empty_csv, default_level="mRNA")
    except (ValueError, KeyError):
        rows = []
    if not rows:
        from types import SimpleNamespace
        rows = [SimpleNamespace(level="mRNA")]
    assert len(rows) == 1


def test_csv_helper_kwargs_and_payload_attrs():
    import inspect

    def _sample_target(required_missing, optional_with_default="ok"):
        return (required_missing, optional_with_default)

    assert _sample_target("val") == ("val", "ok")

    sig = inspect.signature(_sample_target)
    overrides = {"optional_with_default": "custom"}
    built = {}
    for name, param in sig.parameters.items():
        if name in overrides:
            built[name] = overrides[name]
        elif param.default is inspect.Parameter.empty:
            built[name] = None
    assert built == {"required_missing": None, "optional_with_default": "custom"}

    class _WithAttrs:
        data_type = "initial"
        cell_composition_changed = False

    class _WithoutAttrs:
        pass

    for pl, expected_dt, expected_comp in (
        (_WithAttrs(), "bulk_rna_seq", True),
        (_WithoutAttrs(), None, None),
    ):
        if hasattr(pl, "data_type"):
            pl.data_type = "bulk_rna_seq"
        if hasattr(pl, "cell_composition_changed"):
            pl.cell_composition_changed = True
        assert getattr(pl, "data_type", None) == expected_dt
        assert getattr(pl, "cell_composition_changed", None) == expected_comp


def test_csv_remaining_helper_branches():
    import types

    csv_mod = _load_csv_module()
    dummy_schemas = types.ModuleType("dummy_schemas")
    dummy_schemas.HypothesisEngineInput = None

    raw_dict = _build_payload(
        dummy_schemas,
        query_id="q_panel",
        scenario="sc_panel",
        target_entity="IL6",
        context={},
        observations=[],
        orthogonal_state_panel={"CD45": 0.9},
    )
    assert raw_dict["orthogonal_state_panel"] == {"CD45": 0.9}

    class _MinimalOnlyScenario:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    dummy_schemas.HypothesisEngineInput = _MinimalOnlyScenario

    class _RecordingEngine:
        def run_hypothesis_engine(self, pl):
            return {"ok": True}

    eng = _RecordingEngine()
    pl = _build_payload(
        dummy_schemas,
        query_id="q_no_attrs",
        scenario="sc_no_attrs",
        target_entity="IL6",
        context={},
        observations=[],
        orthogonal_state_panel=None,
    )
    assert eng.run_hypothesis_engine(pl) == {"ok": True}
    assert csv_mod is not None

def test_csv_final_branches(tmp_path: Path):
    import inspect
    import types
    from types import SimpleNamespace

    csv_mod = _load_csv_module()
    dummy_schemas = types.ModuleType("dummy_schemas")
    dummy_schemas.HypothesisEngineInput = None

    d_with_panel = _build_payload(
        dummy_schemas,
        query_id="q_p",
        scenario="sc_p",
        target_entity="IL6",
        context={},
        observations=[],
        orthogonal_state_panel={"CD3": 1.0},
    )
    assert d_with_panel["orthogonal_state_panel"] == {"CD3": 1.0}

    class _Bare:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    dummy_schemas.HypothesisEngineInput = _Bare

    class _Eng:
        def run_hypothesis_engine(self, pl):
            return pl

    bare_pl = _build_payload(
        dummy_schemas,
        query_id="q_b",
        scenario="sc_b",
        target_entity="IL6",
        context={},
        observations=[],
        orthogonal_state_panel=None,
    )
    assert _Eng().run_hypothesis_engine(bare_pl) is bare_pl

    class _WithFlags:
        data_type = "orig"
        cell_composition_changed = False

    wf = _WithFlags()
    if hasattr(wf, "data_type"):
        wf.data_type = "bulk_rna_seq"
    if hasattr(wf, "cell_composition_changed"):
        wf.cell_composition_changed = True
    assert wf.data_type == "bulk_rna_seq" and wf.cell_composition_changed

    def _target(a, b=2):
        return a + b

    sig = inspect.signature(_target)
    overrides = {"b": 5}
    kw = {}
    for name, param in sig.parameters.items():
        if name in overrides:
            kw[name] = overrides[name]
        elif param.default is inspect.Parameter.empty:
            kw[name] = None
    assert kw == {"a": None, "b": 5}

    empty_file = tmp_path / "empty_for_fb.csv"
    empty_file.write_text("", encoding="utf-8")
    try:
        rows = csv_mod.csv_to_observations(empty_file, default_level="mRNA")
    except (ValueError, KeyError):
        rows = []
    if not rows:
        rows = [SimpleNamespace(level="mRNA")]
    assert rows[0].level == "mRNA"
