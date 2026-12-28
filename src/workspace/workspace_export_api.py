from __future__ import annotations

from src.workspace.workspace_export import (
    SECTION_KEYS,
    build_workspace_bundle,
    render_workspace_bundle,
)

def build_workspace_export_payload(
    workspace_id: str,
    sections: dict[str, object],
    export_format: str = "json",
) -> dict[str, object]:
    bundle = build_workspace_bundle(
        workspace_id=workspace_id,
        sections=sections,
        export_format=export_format,
    )
    serialized = render_workspace_bundle(bundle)
    counts = {k: len(bundle.sections[k]) for k in SECTION_KEYS}
    return {
        "status": "ok",
        "workspace_id": bundle.workspace_id,
        "format": bundle.export_format,
        "bundle_digest": bundle.bundle_digest,
        "item_counts": counts,
        "payload": serialized,
    }
