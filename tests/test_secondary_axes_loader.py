from __future__ import annotations

from pathlib import Path
import pytest

from hypothesis_engine_v0_1.secondary_axes import (
    DEFAULT_SECONDARY_AXES_BUNDLE,
    get_secondary_axes,
    load_secondary_axes_bundle,
)


def test_load_default_secondary_axes_bundle_and_axes() -> None:
    assert DEFAULT_SECONDARY_AXES_BUNDLE.exists()
    bundle = load_secondary_axes_bundle()
    axes = get_secondary_axes(bundle)
    assert len(axes) == 8


def test_get_secondary_axes_default_bundle() -> None:
    axes = get_secondary_axes()
    assert len(axes) == 8


def test_load_secondary_axes_bundle_invalid_root_raises(tmp_path: Path) -> None:
    bad_yaml = tmp_path / "invalid_root.yaml"
    bad_yaml.write_text("- not_a_mapping\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid secondary axes YAML structure"):
        load_secondary_axes_bundle(bad_yaml)


def test_get_secondary_axes_missing_list_raises() -> None:
    with pytest.raises(ValueError, match="Missing 'secondary_axes' list"):
        get_secondary_axes({})