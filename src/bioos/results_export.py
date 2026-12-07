from __future__ import annotations



from collections.abc import Iterable, Mapping, Sequence

import csv

import dataclasses

from datetime import datetime, timezone

import io

import json

import math

import os

from pathlib import Path

from typing import Any, Literal



from pydantic import BaseModel, ConfigDict, Field, field_validator



from bioos.ranking_consistency import MultiRunConsistencyReport

from bioos.target_pathway_workflow import TargetPathwayWorkflowResult



ArtifactKind = Literal[

    "ranked_targets",

    "filtered_pathways",

    "pairwise_consistency",

    "multirun_consistency",

    "pathway_workflow",

]

ExportFormat = Literal["json", "jsonl", "csv"]

WorkflowSection = Literal["pathways", "targets"]





def _require_non_empty_text(value: Any, label: str) -> str:

    if not isinstance(value, str):

        raise TypeError(f"Parameter '{label}' must be a string.")

    cleaned = value.strip()

    if not cleaned:

        raise ValueError(f"Parameter '{label}' must not be an empty string.")

    return cleaned





def _require_strict_bool(value: Any, label: str) -> bool:

    if not isinstance(value, bool):

        raise TypeError(f"The '{label}' parameter must be a boolean value.")

    return value





class ExportConfig(BaseModel):

    """Configuration for exporting analysis results and consistency reports."""



    model_config = ConfigDict(strict=True)



    output_path: str

    fmt: ExportFormat = "json"

    overwrite: bool = True

    ensure_parent_dir: bool = True

    float_precision: int | None = None

    csv_delimiter: str = ","



    @field_validator("output_path")

    @classmethod

    def _validate_output_path(cls, value: str) -> str:

        return _require_non_empty_text(value, "output_path")



    @field_validator("float_precision")

    @classmethod

    def _validate_float_precision(cls, value: int | None) -> int | None:

        if value is None:

            return None

        if isinstance(value, bool) or not isinstance(value, int):

            raise TypeError("The parameter 'float_precision' must be an integer or None.")
        if value < 1 or value > 15:

            raise ValueError("The 'float_precision' parameter should be in the range from 1 to 15.")

        return value



    @field_validator("csv_delimiter")

    @classmethod

    def _validate_csv_delimiter(cls, value: str) -> str:

        if not isinstance(value, str) or len(value) != 1 or value in ("\n", "\r"):

            raise ValueError("The 'csv_delimiter' parameter should be a single printable character.")

        return value





class ExportManifest(BaseModel):

    """Metadata of the exported dataset or consistency report."""



    model_config = ConfigDict(strict=True)



    schema_version: str = "1.0.0"

    generated_at_utc: str

    artifact_kind: ArtifactKind

    fmt: ExportFormat

    record_count: int = Field(ge=0)

    metadata: dict[str, Any] = Field(default_factory=dict)



    @field_validator("schema_version", "generated_at_utc")

    @classmethod

    def _validate_manifest_strings(cls, value: str) -> str:

        return _require_non_empty_text(value, "manifest_field")





class ExportResult(BaseModel):

    """Final information about the exported file and manifest."""



    model_config = ConfigDict(strict=True)



    output_path: str

    manifest_path: str | None = None

    bytes_written: int = Field(ge=0)

    manifest: ExportManifest



    @field_validator("output_path")

    @classmethod

    def _validate_out_path(cls, value: str) -> str:

        return _require_non_empty_text(value, "output_path")





def _sanitize_value(value: Any, precision: int | None) -> Any:

    if value is None or isinstance(value, (bool, str)):

        return value

    if isinstance(value, int):

        return value

    if isinstance(value, float):

        if not math.isfinite(value):

            raise ValueError("The exported floating-point number should be finite.")

        return round(value, precision) if precision is not None else value

    if isinstance(value, BaseModel):

        return _sanitize_value(value.model_dump(mode="python"), precision)

    if dataclasses.is_dataclass(value) and not isinstance(value, type):

        return _sanitize_value(dataclasses.asdict(value), precision)

    if isinstance(value, Mapping):

        sanitized_map: dict[str, Any] = {}

        for k, v in value.items():

            key_str = _require_non_empty_text(k, "mapping_key")

            sanitized_map[key_str] = _sanitize_value(v, precision)

        return sanitized_map

    if isinstance(value, (list, tuple)):

        return [_sanitize_value(item, precision) for item in value]

    raise TypeError(f"Unsupported type for export: {type(value).__name__}.")





def _normalize_records(

    records: Iterable[Any],

    precision: int | None,

) -> list[dict[str, Any]]:

    if isinstance(records, (str, bytes)) or not isinstance(records, Iterable):

        raise TypeError("The 'records' parameter must be an iterable collection of records.")



    normalized: list[dict[str, Any]] = []

    for item in records:

        if isinstance(item, BaseModel):

            dumped = item.model_dump(mode="python")

            normalized.append(_sanitize_value(dumped, precision))

        elif dataclasses.is_dataclass(item) and not isinstance(item, type):

            normalized.append(_sanitize_value(dataclasses.asdict(item), precision))

        elif isinstance(item, Mapping):

            clean_row: dict[str, Any] = {}

            for key, val in item.items():

                key_name = _require_non_empty_text(key, "column_name")

                clean_row[key_name] = _sanitize_value(val, precision)

            normalized.append(clean_row)

        else:

            raise TypeError(

"Each record should be a dictionary/mapping, dataclass, or Pydantic model."
            )

    return normalized





def _collect_csv_columns(rows: Sequence[Mapping[str, Any]]) -> list[str]:

    columns: list[str] = []

    seen: set[str] = set()

    for row in rows:

        for col in row.keys():

            if col not in seen:

                seen.add(col)

                columns.append(col)

    return columns





def _format_csv_cell(value: Any) -> str:

    if value is None:

        return ""

    if isinstance(value, (dict, list)):

        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    return str(value)





def _render_csv_text(rows: Sequence[Mapping[str, Any]], delimiter: str) -> str:

    columns = _collect_csv_columns(rows)

    if not columns:

        return ""

    buffer = io.StringIO(newline="")

    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\n")

    writer.writerow(columns)

    for row in rows:

        writer.writerow([_format_csv_cell(row.get(col)) for col in columns])

    return buffer.getvalue()





def _render_jsonl_text(rows: Sequence[Mapping[str, Any]]) -> str:

    if not rows:

        return ""

    lines = [json.dumps(row, ensure_ascii=False) for row in rows]

    return "\n".join(lines) + "\n"





def _write_atomic_text(target_path: Path, content: str, overwrite: bool, ensure_parent_dir: bool) -> int:

    if target_path.exists() and target_path.is_dir():

        raise IsADirectoryError(f"Specified path is a directory: '{target_path}'.")

    if target_path.exists() and not overwrite:

        raise FileExistsError(f"File already exists and overwrite=False: '{target_path}'.")



    parent = target_path.parent

    if ensure_parent_dir:

        parent.mkdir(parents=True, exist_ok=True)

    elif not parent.exists():

        raise FileNotFoundError(f"Parent directory does not exist: '{parent}'.")



    encoded = content.encode("utf-8")

    temp_path = parent / f".{target_path.name}.{os.getpid()}.tmp"

    try:

        temp_path.write_bytes(encoded)

        os.replace(temp_path, target_path)

    finally:

        if temp_path.exists():

            temp_path.unlink()

    return len(encoded)





def _build_manifest(

    artifact_kind: ArtifactKind,

    fmt: ExportFormat,

    record_count: int,

    metadata: Mapping[str, Any] | None,

    precision: int | None,

) -> ExportManifest:

    clean_meta = _sanitize_value(dict(metadata) if metadata is not None else {}, precision)

    return ExportManifest(

        generated_at_utc=datetime.now(timezone.utc).isoformat(),

        artifact_kind=artifact_kind,

        fmt=fmt,

        record_count=record_count,

        metadata=clean_meta,

    )





def _manifest_path_for(output_path: Path) -> Path:

    return output_path.with_name(f"{output_path.stem}.manifest.json")





def _finalize_export(

    *,

    rendered: str,

    manifest: ExportManifest,

    config: ExportConfig,

    write_manifest: bool,

) -> ExportResult:

    out_file = Path(config.output_path)

    bytes_written = _write_atomic_text(

        out_file,

        rendered,

        overwrite=config.overwrite,

        ensure_parent_dir=config.ensure_parent_dir,

    )



    manifest_file_str: str | None = None

    if write_manifest:

        m_path = _manifest_path_for(out_file)

        m_text = json.dumps(manifest.model_dump(mode="python"), ensure_ascii=False, indent=2) + "\n"

        _write_atomic_text(

            m_path,

            m_text,

            overwrite=config.overwrite,

            ensure_parent_dir=config.ensure_parent_dir,

        )

        manifest_file_str = str(m_path)



    return ExportResult(

        output_path=str(out_file),

        manifest_path=manifest_file_str,

        bytes_written=bytes_written,

        manifest=manifest,

    )





def export_records(

    records: Iterable[Any],

    *,

    artifact_kind: ArtifactKind,

    config: ExportConfig,

    metadata: Mapping[str, Any] | None = None,

    write_manifest: bool = True,

) -> ExportResult:

    """Exports records, dataclasses, or Pydantic models in JSON, JSONL, or CSV formats with a manifest."""

    if not isinstance(config, ExportConfig):

        raise TypeError("The 'config' parameter must be an instance of ExportConfig.")

    _require_strict_bool(write_manifest, "write_manifest")



    rows = _normalize_records(records, config.float_precision)

    manifest = _build_manifest(

        artifact_kind=artifact_kind,

        fmt=config.fmt,

        record_count=len(rows),

        metadata=metadata,

        precision=config.float_precision,

    )



    if config.fmt == "json":

        payload = {"manifest": manifest.model_dump(mode="python"), "records": rows}

        rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    elif config.fmt == "jsonl":

        rendered = _render_jsonl_text(rows)

    else:

        rendered = _render_csv_text(rows, config.csv_delimiter)



    return _finalize_export(

        rendered=rendered,

        manifest=manifest,

        config=config,

        write_manifest=write_manifest,

    )





def export_consistency_report(

    report: MultiRunConsistencyReport,

    *,

    config: ExportConfig,

    metadata: Mapping[str, Any] | None = None,

    write_manifest: bool = True,

) -> ExportResult:

    """Exports the multi-run ranking consistency report in JSON, JSONL, or CSV."""
    if not isinstance(report, MultiRunConsistencyReport):

        raise TypeError("The 'report' parameter must be an instance of MultiRunConsistencyReport.")

    if not isinstance(config, ExportConfig):

        raise TypeError("The 'config' parameter must be an instance of ExportConfig.")

    _require_strict_bool(write_manifest, "write_manifest")



    summary_rows = _normalize_records(report.target_summaries, config.float_precision)

    manifest = _build_manifest(

        artifact_kind="multirun_consistency",

        fmt=config.fmt,

        record_count=len(summary_rows),

        metadata=metadata,

        precision=config.float_precision,

    )



    if config.fmt == "json":

        sanitized_report = _sanitize_value(report.model_dump(mode="python"), config.float_precision)

        payload = {"manifest": manifest.model_dump(mode="python"), "report": sanitized_report}

        rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    elif config.fmt == "jsonl":

        rendered = _render_jsonl_text(summary_rows)

    else:

        rendered = _render_csv_text(summary_rows, config.csv_delimiter)



    return _finalize_export(

        rendered=rendered,

        manifest=manifest,

        config=config,

        write_manifest=write_manifest,

    )





def export_workflow_result(

    workflow: TargetPathwayWorkflowResult,

    *,

    config: ExportConfig,

    section: WorkflowSection = "pathways",

    metadata: Mapping[str, Any] | None = None,

    write_manifest: bool = True,

) -> ExportResult:

    """Exports the result of the target prioritization pipeline and path aggregation."""
    if not isinstance(workflow, TargetPathwayWorkflowResult):

        raise TypeError("The 'workflow' parameter must be an instance of TargetPathwayWorkflowResult.")

    if not isinstance(config, ExportConfig):

        raise TypeError("The 'config' parameter must be an instance of ExportConfig.")

    if section not in ("pathways", "targets"):

        raise ValueError("The 'section' parameter must be either 'pathways' or 'targets'.")

    _require_strict_bool(write_manifest, "write_manifest")



    selected_items = workflow.pathways if section == "pathways" else workflow.targets

    section_rows = _normalize_records(selected_items, config.float_precision)

    manifest = _build_manifest(

        artifact_kind="pathway_workflow",

        fmt=config.fmt,

        record_count=len(section_rows),

        metadata=metadata,

        precision=config.float_precision,

    )



    if config.fmt == "json":

        sanitized_workflow = _sanitize_value(workflow.model_dump(mode="python"), config.float_precision)

        payload = {"manifest": manifest.model_dump(mode="python"), "workflow": sanitized_workflow}

        rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    elif config.fmt == "jsonl":

        rendered = _render_jsonl_text(section_rows)

    else:

        rendered = _render_csv_text(section_rows, config.csv_delimiter)



    return _finalize_export(

        rendered=rendered,

        manifest=manifest,

        config=config,

        write_manifest=write_manifest,

    )