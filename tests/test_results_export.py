import csv
import json
import os
from dataclasses import dataclass
from pathlib import Path
import pytest
from pydantic import ValidationError

from bioos.ranking_consistency import ConsistencyConfig, TopKStabilityMetric, summarize_ranking_stability
from bioos.results_export import (
    ExportConfig,
    ExportManifest,
    ExportResult,
    _require_non_empty_text,
    _require_strict_bool,
    export_consistency_report,
    export_records,
    export_workflow_result,
)
from bioos.target_pathway_workflow import prioritize_and_aggregate_targets



@dataclass
class _SampleMetric:
    ratio: float
    label: str

def _sample_report():
    runs = {
        "run_a": [{"target": "TP53", "rank": 1}, {"target": "AKT1", "rank": 2}],
        "run_b": [{"target": "TP53", "rank": 2}, {"target": "AKT1", "rank": 1}],
    }
    return summarize_ranking_stability(runs, config=ConsistencyConfig(top_k_values=(1,)))


def _sample_workflow():
    records = [
        {"target_id": "TP53", "metrics": {"score": 0.9}},
        {"target_id": "AKT1", "metrics": {"score": 0.7}},
        {"target_id": "MDM2", "metrics": {"score": 0.5}},
    ]
    group_map = {"TP53": "p53_pathway", "AKT1": "pi3k_pathway", "MDM2": "p53_pathway"}
    return prioritize_and_aggregate_targets(records, {"score": 1.0}, group_map)


def test_export_records_json_jsonl_and_csv(tmp_path: Path):
    nested_model = TopKStabilityMetric(k=1, jaccard=0.5, overlap=1.0, shared_count=1)
    rows = [
        {
            "target": "G1",
            "count": 10,
            "score": 0.912345,
            "nested": {"k": 1.2345, "model": nested_model, "dc": _SampleMetric(ratio=0.12345, label="ok")},
            "tags": ["a", "b"],
            "opt": None,
        },
        {"target": "G2", "count": 20, "score": 0.456789, "nested": {"k": 2.3456}, "tags": ["c"], "opt": True},
    ]

    json_path = tmp_path / "targets.json"
    cfg_json = ExportConfig(output_path=str(json_path), fmt="json", float_precision=3)
    res_json = export_records(
        rows,
        artifact_kind="ranked_targets",
        config=cfg_json,
        metadata={"pipeline": "bioos", "top_n": 2},
    )
    assert isinstance(res_json, ExportResult)
    assert isinstance(res_json.manifest, ExportManifest)
    assert res_json.manifest.record_count == 2
    assert res_json.manifest_path is not None and Path(res_json.manifest_path).exists()
    loaded_json = json.loads(json_path.read_text(encoding="utf-8"))
    assert loaded_json["records"][0]["score"] == 0.912
    assert loaded_json["records"][0]["count"] == 10
    assert loaded_json["records"][0]["nested"]["model"]["k"] == 1

    jsonl_path = tmp_path / "targets.jsonl"
    cfg_jsonl = ExportConfig(output_path=str(jsonl_path), fmt="jsonl", float_precision=None, ensure_parent_dir=False)
    res_jsonl = export_records(rows, artifact_kind="ranked_targets", config=cfg_jsonl, write_manifest=False)
    assert res_jsonl.manifest_path is None
    lines = jsonl_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2

    csv_path = tmp_path / "targets.csv"
    cfg_csv = ExportConfig(output_path=str(csv_path), fmt="csv", csv_delimiter=";")
    res_csv = export_records(rows, artifact_kind="ranked_targets", config=cfg_csv)
    assert res_csv.bytes_written > 0
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        parsed_csv = list(csv.reader(fh, delimiter=";"))
    assert parsed_csv[0] == ["target", "count", "score", "nested", "tags", "opt"]
    assert parsed_csv[1][5] == ""


def test_export_empty_and_pydantic_models(tmp_path: Path):
    rep = _sample_report()

    empty_csv = tmp_path / "empty.csv"
    res_empty_csv = export_records(
        [],
        artifact_kind="filtered_pathways",
        config=ExportConfig(output_path=str(empty_csv), fmt="csv"),
    )
    assert res_empty_csv.bytes_written == 0
    assert empty_csv.read_text(encoding="utf-8") == ""

    empty_jsonl = tmp_path / "empty.jsonl"
    res_empty_jsonl = export_records(
        [],
        artifact_kind="filtered_pathways",
        config=ExportConfig(output_path=str(empty_jsonl), fmt="jsonl"),
    )
    assert res_empty_jsonl.bytes_written == 0

    models_jsonl = tmp_path / "pairs.jsonl"
    res_models = export_records(
        rep.pairwise,
        artifact_kind="pairwise_consistency",
        config=ExportConfig(output_path=str(models_jsonl), fmt="jsonl", float_precision=4),
    )
    assert res_models.manifest.record_count == 1


def test_export_consistency_report_all_formats(tmp_path: Path):
    rep = _sample_report()

    rep_json = tmp_path / "report.json"
    res_j = export_consistency_report(rep, config=ExportConfig(output_path=str(rep_json), fmt="json"))
    data_j = json.loads(rep_json.read_text(encoding="utf-8"))
    assert data_j["manifest"]["artifact_kind"] == "multirun_consistency"
    assert len(data_j["report"]["target_summaries"]) == 2
    assert res_j.bytes_written > 0

    rep_jsonl = tmp_path / "report.jsonl"
    res_l = export_consistency_report(
        rep,
        config=ExportConfig(output_path=str(rep_jsonl), fmt="jsonl"),
        write_manifest=False,
    )
    assert res_l.manifest_path is None
    assert len(rep_jsonl.read_text(encoding="utf-8").strip().splitlines()) == 2

    rep_csv = tmp_path / "report.csv"
    res_c = export_consistency_report(
        rep,
        config=ExportConfig(output_path=str(rep_csv), fmt="csv"),
        write_manifest=False,
    )
    assert res_c.manifest.record_count == 2
    assert res_c.manifest_path is None
    assert rep_csv.exists()


def test_export_workflow_result_all_formats_and_sections(tmp_path: Path):
    wf = _sample_workflow()

    wf_json = tmp_path / "workflow.json"
    res_j = export_workflow_result(wf, config=ExportConfig(output_path=str(wf_json), fmt="json"))
    data_j = json.loads(wf_json.read_text(encoding="utf-8"))
    assert data_j["manifest"]["artifact_kind"] == "pathway_workflow"
    assert len(data_j["workflow"]["pathways"]) == 2
    assert res_j.bytes_written > 0

    wf_jsonl = tmp_path / "workflow_pathways.jsonl"
    res_l = export_workflow_result(
        wf,
        config=ExportConfig(output_path=str(wf_jsonl), fmt="jsonl"),
        section="pathways",
        write_manifest=False,
    )
    assert res_l.manifest_path is None
    assert len(wf_jsonl.read_text(encoding="utf-8").strip().splitlines()) == 2

    wf_csv = tmp_path / "workflow_targets.csv"
    res_c = export_workflow_result(
        wf,
        config=ExportConfig(output_path=str(wf_csv), fmt="csv"),
        section="targets",
        write_manifest=False,
    )
    assert res_c.manifest.record_count == 3
    assert res_c.manifest_path is None
    assert wf_csv.exists()


def test_export_errors_and_filesystem_guards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    with pytest.raises(TypeError):
        _require_non_empty_text(None, "label")

    with pytest.raises(TypeError):
        _require_strict_bool("true", "flag")

    with pytest.raises(TypeError):
        ExportConfig._validate_float_precision(True)  # type: ignore[arg-type]

    target_file = tmp_path / "exists.json"
    target_file.write_text("{}", encoding="utf-8")

    with pytest.raises(FileExistsError):
        export_records(
            [{"target": "G1"}],
            artifact_kind="ranked_targets",
            config=ExportConfig(output_path=str(target_file), overwrite=False),
        )

    with pytest.raises(IsADirectoryError):
        export_records(
            [{"target": "G1"}],
            artifact_kind="ranked_targets",
            config=ExportConfig(output_path=str(tmp_path), overwrite=True),
        )

    missing_parent = tmp_path / "no_dir" / "out.json"
    with pytest.raises(FileNotFoundError):
        export_records(
            [{"target": "G1"}],
            artifact_kind="ranked_targets",
            config=ExportConfig(output_path=str(missing_parent), ensure_parent_dir=False),
        )

    def _fail_replace(src: os.PathLike[str] | str, dst: os.PathLike[str] | str) -> None:
        raise OSError("simulated replace failure")

    monkeypatch.setattr(os, "replace", _fail_replace)
    with pytest.raises(OSError, match="simulated replace failure"):
        export_records(
            [{"target": "G1"}],
            artifact_kind="ranked_targets",
            config=ExportConfig(output_path=str(tmp_path / "fail_replace.json")),
        )
    assert list(tmp_path.glob("*.tmp")) == []
    monkeypatch.undo()

    with pytest.raises(ValueError):
        export_records(
            [{"target": "G1", "score": float("nan")}],
            artifact_kind="ranked_targets",
            config=ExportConfig(output_path=str(tmp_path / "nan.json")),
        )

    with pytest.raises(TypeError):
        export_records(
            [{"target": "G1", "bad": object()}],
            artifact_kind="ranked_targets",
            config=ExportConfig(output_path=str(tmp_path / "obj.json")),
        )

    with pytest.raises(TypeError):
        export_records(
            "not_iterable",
            artifact_kind="ranked_targets",
            config=ExportConfig(output_path=str(tmp_path / "x.json")),
        )

    with pytest.raises(TypeError):
        export_records(
            [123],  # type: ignore[list-item]
            artifact_kind="ranked_targets",
            config=ExportConfig(output_path=str(tmp_path / "y.json")),
        )

    with pytest.raises(TypeError):
        export_records(
            [],
            artifact_kind="ranked_targets",
            config="bad_cfg",  # type: ignore[arg-type]
        )

    with pytest.raises(TypeError):
        export_consistency_report(
            "bad_rep",  # type: ignore[arg-type]
            config=ExportConfig(output_path=str(tmp_path / "z.json")),
        )

    with pytest.raises(TypeError):
        export_consistency_report(
            _sample_report(),
            config="bad_cfg",  # type: ignore[arg-type]
        )

    with pytest.raises(TypeError):
        export_workflow_result(
            "bad_wf",  # type: ignore[arg-type]
            config=ExportConfig(output_path=str(tmp_path / "w1.json")),
        )

    with pytest.raises(TypeError):
        export_workflow_result(
            _sample_workflow(),
            config="bad_cfg",  # type: ignore[arg-type]
        )

    with pytest.raises(ValueError):
        export_workflow_result(
            _sample_workflow(),
            config=ExportConfig(output_path=str(tmp_path / "w2.json")),
            section="invalid",  # type: ignore[arg-type]
        )

    with pytest.raises(ValidationError):
        ExportConfig(output_path="   ")

    with pytest.raises(ValidationError):
        ExportConfig(output_path=str(tmp_path / "p.json"), float_precision=True)  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        ExportConfig(output_path=str(tmp_path / "p.json"), float_precision=0)

    with pytest.raises(ValidationError):
        ExportConfig(output_path=str(tmp_path / "p.json"), float_precision=20)

    with pytest.raises(ValidationError):
        ExportConfig(output_path=str(tmp_path / "p.json"), csv_delimiter="::")