from pathlib import Path

AXIS_SLUGS = [
    "inflammation_hypoxia",
    "inflammation_interferon",
    "inflammation_tnf_il1",
    "hypoxia_cell_composition",
]

def test_remaining_four_axis_files_exist_and_hygiene_clean():
    rules_dir = Path("rules/sets")
    seen_ids = set()
    for slug in AXIS_SLUGS:
        p = rules_dir / f"{slug}_integration.yaml"
        assert p.is_file(), f'Missing {p}'
        raw = p.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM in {p}"
        assert b"\r\n" not in raw, f"CRLF in {p}"
        text = raw.decode("utf-8")
        assert f"axis_id: {slug}_integration" in text
        assert f"secondary_axis: {slug}" in text
        assert "measurements:" in text
        seen_ids.add(slug)
    assert len(seen_ids) == 4
