from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml


DEFAULT_SECONDARY_AXES_BUNDLE = (
    Path(__file__).resolve().parents[1] / "config" / "secondary_axes_all_8.yaml"
)


def load_secondary_axes_bundle(bundle_path: Path | str | None = None) -> dict[str, Any]:
    path = Path(bundle_path) if bundle_path is not None else DEFAULT_SECONDARY_AXES_BUNDLE
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid secondary axes YAML structure in {path}")
    return data


def get_secondary_axes(bundle: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    resolved = bundle if bundle is not None else load_secondary_axes_bundle()
    axes = resolved.get("secondary_axes")
    if not isinstance(axes, list):
        raise ValueError("Missing 'secondary_axes' list in bundle")
    return axes