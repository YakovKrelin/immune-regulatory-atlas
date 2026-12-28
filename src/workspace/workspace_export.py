from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json

EXPORT_FORMATS = ("json", "jsonl")
SECTION_KEYS = ("hypotheses", "evidence", "conflicts")

@dataclass(frozen=True)
class WorkspaceBundle:
    workspace_id: str
    export_format: str
    sections: dict[str, list[dict[str, object]]]
    bundle_digest: str

def _canonical_section(rows: object, name: str) -> list[dict[str, object]]:
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError(f"Section {name!r} must be a list of objects")
    normalized = [
        json.loads(json.dumps(row, sort_keys=True, separators=(",", ":")))
        for row in rows
    ]
    return sorted(
        normalized,
        key=lambda item: json.dumps(item, sort_keys=True, separators=(",", ":")),
    )

def build_workspace_bundle(
    workspace_id: str,
    sections: dict[str, object],
    export_format: str = "json",
) -> WorkspaceBundle:
    if not isinstance(workspace_id, str) or not workspace_id.strip():
        raise ValueError("workspace_id must be a non-empty string")
    fmt = export_format.strip().lower()
    if fmt not in EXPORT_FORMATS:
        raise ValueError(f"Unsupported export_format: {export_format!r}")
    if not isinstance(sections, dict):
        raise ValueError("sections must be a dict")
    clean_sections: dict[str, list[dict[str, object]]] = {}
    for key in SECTION_KEYS:
        clean_sections[key] = _canonical_section(sections.get(key, []), key)
    manifest = {
        "workspace_id": workspace_id.strip(),
        "sections": clean_sections,
    }
    raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return WorkspaceBundle(
        workspace_id=workspace_id.strip(),
        export_format=fmt,
        sections=clean_sections,
        bundle_digest=digest,
    )

def render_workspace_bundle(bundle: WorkspaceBundle) -> str:
    if bundle.export_format == "json":
        envelope = {
            "workspace_id": bundle.workspace_id,
            "bundle_digest": bundle.bundle_digest,
            "sections": bundle.sections,
        }
        return json.dumps(envelope, indent=2, sort_keys=True) + "\n"
    lines: list[str] = []
    for section_name in SECTION_KEYS:
        for row in bundle.sections[section_name]:
            rec = {
                "workspace_id": bundle.workspace_id,
                "bundle_digest": bundle.bundle_digest,
                "section": section_name,
                "record": row,
            }
            lines.append(json.dumps(rec, sort_keys=True, separators=(",", ":")))
    return ("\n".join(lines) + "\n") if lines else ""
