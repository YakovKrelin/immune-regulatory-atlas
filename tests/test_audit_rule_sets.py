from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path
from types import MappingProxyType, SimpleNamespace


def _load_audit_module():
    repo_root = Path(__file__).resolve().parent.parent
    script_path = repo_root / "scripts" / "audit_rule_sets.py"
    spec = importlib.util.spec_from_file_location("audit_rule_sets", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


audit_mod = _load_audit_module()


def _make_bundle(
    *,
    rules: dict | None = None,
    hypotheses: dict | None = None,
    conflicts: dict | None = None,
    measurements: tuple | list = (),
    limitations: dict | None = None,
    programs: dict | None = None,
):
    return SimpleNamespace(
        rules=MappingProxyType(rules if rules is not None else {}),
        hypotheses=MappingProxyType(hypotheses if hypotheses is not None else {}),
        conflicts=MappingProxyType(conflicts if conflicts is not None else {}),
        discriminating_measurements=tuple(measurements),
        limitations=MappingProxyType(limitations if limitations is not None else {}),
        programs=MappingProxyType(programs if programs is not None else {}),
    )


def _valid_bundle_for(prefix: str, prog_name: str):
    rid = f"{prefix}R001"
    hid1 = f"{prefix}H001"
    hid2 = f"{prefix}H002"
    cid_opp = f"{prefix}C001_VS"
    cid_mixed = f"{prefix}C002_MIXED_DIRECTIONS"
    mid = f"{prefix}M001"
    lid = f"{prefix}L001"

    return _make_bundle(
        programs={prog_name: {"direction": "UP"}},
        rules={
            rid: {
                "rule_id": rid,
                "when_all": ({"program": prog_name, "direction": "UP"},),
                "supports_hypotheses": (hid1,),
                "attach_limitation": lid,
            }
        },
        hypotheses={
            hid1: {
                "hypothesis_id": hid1,
                "supporting_rules": (rid,),
                "conflicting_hypotheses": (hid2,),
                "programs": (prog_name,),
            },
            hid2: {
                "hypothesis_id": hid2,
                "supporting_rules": (rid,),
                "conflicting_hypotheses": (hid1,),
                "programs": (prog_name,),
            },
        },
        conflicts={
            cid_opp: {
                "conflict_id": cid_opp,
                "kind": "hypothesis_opposition",
                "target_mode": "hard_abstention",
                "rationale": "Mutually exclusive states.",
                "raw": {
                    "left": {"hypothesis": hid1},
                    "right": {"hypothesis": hid2},
                },
            },
            cid_mixed: {
                "conflict_id": cid_mixed,
                "kind": "partial_marker_conflict",
                "within_program": True,
                "on_mixed_directions": True,
                "target_mode": "weak_inference",
                "rationale": "Mixed directions downgrade to weak inference.",
                "raw": {
                    "within_program": True,
                    "on_mixed_directions": True,
                    "target_mode": "weak_inference",
                    "rationale": "Mixed directions downgrade to weak inference.",
                },
            },
        },
        measurements=(
            {
                "measurement_id": mid,
                "discriminates": (hid1, hid2),
            },
        ),
        limitations={
            lid: {
                "limitation_id": lid,
                "code": "MISSING_TIMEPOINT",
                "text": "Requires kinetic sampling.",
            }
        },
    )


def test_fix_quotes_dry_run_and_apply(tmp_path: Path):
    sets_dir = tmp_path / "rules" / "sets"
    target_dir = sets_dir / "inflammation_core_rules"
    target_dir.mkdir(parents=True)

    yaml_file = target_dir / "hypotheses.yaml"
    yaml_file.write_text(
        "- hypothesis_id: \"'INF_H001'\"  # double-wrapped single quote\n"
        "- hypothesis_id: '\"INF_H002\"'\n"
        "- hypothesis_id: 'INF_H003'\n",
        encoding="utf-8",
    )

    dry_updates = audit_mod.fix_quotes_across_rule_sets(sets_dir, dry_run=True)
    assert dry_updates == {yaml_file: 2}
    assert "\"'INF_H001'\"" in yaml_file.read_text(encoding="utf-8")

    applied_updates = audit_mod.fix_quotes_across_rule_sets(sets_dir, dry_run=False)
    assert applied_updates == {yaml_file: 2}
    updated_text = yaml_file.read_text(encoding="utf-8")
    assert "- hypothesis_id: 'INF_H001' # double-wrapped single quote" in updated_text
    assert '- hypothesis_id: "INF_H002"' in updated_text
    assert "- hypothesis_id: 'INF_H003'" in updated_text


def test_fix_quotes_end_to_end_on_copied_rule_sets(monkeypatch, tmp_path: Path, capsys):
    repo_root = Path(__file__).resolve().parent.parent
    source_sets_dir = repo_root / "rules" / "sets"
    assert source_sets_dir.is_dir()

    copied_sets_dir = tmp_path / "rules" / "sets"
    shutil.copytree(source_sets_dir, copied_sets_dir)

    injected_files = 0
    for rs_name in audit_mod.RULE_SET_PREFIXES:
        rs_dir = copied_sets_dir / rs_name
        for yaml_file in sorted(rs_dir.iterdir()):
            if yaml_file.is_file() and yaml_file.suffix.lower() in (".yaml", ".yml"):
                text = yaml_file.read_text(encoding="utf-8")
                updated_lines = []
                file_changed = False
                for line in text.splitlines(keepends=True):
                    if not file_changed:
                        body = line[:-2] if line.endswith("\r\n") else line[:-1] if line.endswith("\n") else line
                        match = audit_mod.ID_LINE_RE.match(body)
                        if match:
                            ending = line[len(body):]
                            prefix, rhs = match.groups()
                            val_part, comment_part = audit_mod._split_value_and_comment(rhs)
                            stripped_val, _ = audit_mod._strip_double_wrapped_quotes(val_part)
                            if len(stripped_val) >= 2 and stripped_val[0] == stripped_val[-1] and stripped_val[0] in ("'", '"'):
                                inner = stripped_val
                            else:
                                inner = f"'{stripped_val.strip()}'"
                            outer_q = '"' if inner.startswith("'") else "'"
                            wrapped_val = f"{outer_q}{inner}{outer_q}"
                            comment_suffix = f" {comment_part}" if comment_part else ""
                            line = f"{prefix}{wrapped_val}{comment_suffix}{ending}"
                            file_changed = True
                    updated_lines.append(line)
                if file_changed:
                    yaml_file.write_text("".join(updated_lines), encoding="utf-8")
                    injected_files += 1

    assert injected_files > 0

    dummy_script = tmp_path / "scripts" / "audit_rule_sets.py"
    dummy_script.parent.mkdir(parents=True)
    dummy_script.write_text("# stub\n", encoding="utf-8")

    monkeypatch.setattr(audit_mod, "__file__", str(dummy_script))
    monkeypatch.setattr("sys.argv", ["audit_rule_sets.py", "--fix-quotes"])

    exit_code = audit_mod.main()
    captured = capsys.readouterr().out

    assert exit_code == 0
    assert "APPLIED QUOTE FIXES:" in captured
    assert "AUDIT PASSED" in captured

    remaining_updates = audit_mod.fix_quotes_across_rule_sets(copied_sets_dir, dry_run=True)
    assert remaining_updates == {}


def test_audit_passes_when_all_eight_bundles_valid(monkeypatch, tmp_path: Path):
    bundles = {
        rs_name: _valid_bundle_for(prefix, f"{prefix}PROG")
        for rs_name, prefix in audit_mod.RULE_SET_PREFIXES.items()
    }

    monkeypatch.setattr(audit_mod, "load_rules_bundle", lambda path: bundles[path.name])

    findings = audit_mod.audit_rule_sets(tmp_path)
    assert findings == []


def test_audit_detects_prefix_reference_conflict_and_measurement_errors(monkeypatch, tmp_path: Path):
    bad_bundle = _make_bundle(
        programs={"INF_PROG": {}},
        rules={
            "WRONG_R001": {
                "rule_id": "WRONG_R001",
                "when_all": ({"program": "MISSING_PROG", "direction": "UP"},),
                "supports_hypotheses": ("INF_H999",),
                "attach_limitation": "INF_L999",
            }
        },
        hypotheses={
            "INF_H001": {
                "hypothesis_id": "INF_H001",
                "supporting_rules": ("INF_R_MISSING",),
                "conflicting_hypotheses": ("INF_H001",),
            },
            "INF_H002": {
                "hypothesis_id": "INF_H002",
                "supporting_rules": (),
            },
        },
        conflicts={
            "INF_C001": {
                "conflict_id": "INF_C001",
                "kind": "hypothesis_opposition",
                "target_mode": "",
                "rationale": "",
                "raw": {
                    "left": {"hypothesis": "INF_H001"},
                    "right": {"hypothesis": "INF_H001"},
                },
            }
        },
        measurements=(
            {
                "measurement_id": "INF_M001",
                "discriminates": ("INF_H001", "INF_H001"),
            },
        ),
        limitations={
            "INF_L001": {
                "limitation_id": "INF_L001",
                "code": "",
                "text": "",
            }
        },
    )

    other_bundles = {
        rs_name: _valid_bundle_for(prefix, f"{prefix}PROG")
        for rs_name, prefix in audit_mod.RULE_SET_PREFIXES.items()
        if rs_name != "inflammation_core_rules"
    }
    other_bundles["inflammation_core_rules"] = bad_bundle

    monkeypatch.setattr(audit_mod, "load_rules_bundle", lambda path: other_bundles[path.name])

    findings = audit_mod.audit_rule_sets(tmp_path)
    messages = [msg for _, _, msg in findings]

    assert any("expected prefix 'INF_'" in m for m in messages)
    assert any("unknown hypothesis 'INF_H999'" in m for m in messages)
    assert any("unknown program 'MISSING_PROG'" in m for m in messages)
    assert any("unknown limitation 'INF_L999'" in m for m in messages)
    assert any("zero supporting_rules" in m for m in messages)
    assert any("self-conflict" in m for m in messages)
    assert any("fewer than 2 distinct hypotheses" in m for m in messages)
    assert any("missing or empty code" in m for m in messages)
    assert any("missing or empty text" in m for m in messages)
    assert any("missing or empty target_mode" in m for m in messages)
    assert any("missing or empty rationale" in m for m in messages)


def test_main_exit_codes(monkeypatch, tmp_path: Path, capsys):
    sets_dir = tmp_path / "rules" / "sets"
    sets_dir.mkdir(parents=True)
    dummy_script = tmp_path / "scripts" / "audit_rule_sets.py"
    dummy_script.parent.mkdir(parents=True)
    dummy_script.write_text("# stub\n", encoding="utf-8")

    monkeypatch.setattr(audit_mod, "__file__", str(dummy_script))

    bundles = {
        rs_name: _valid_bundle_for(prefix, f"{prefix}PROG")
        for rs_name, prefix in audit_mod.RULE_SET_PREFIXES.items()
    }
    monkeypatch.setattr(audit_mod, "load_rules_bundle", lambda path: bundles[path.name])
    monkeypatch.setattr("sys.argv", ["audit_rule_sets.py"])

    assert audit_mod.main() == 0
    assert "AUDIT PASSED" in capsys.readouterr().out

    bundles["inflammation_core_rules"] = _make_bundle(
        hypotheses={
            "BAD_H001": {
                "hypothesis_id": "BAD_H001",
                "supporting_rules": (),
            }
        }
    )
    assert audit_mod.main() == 1
    assert "AUDIT FAILED" in capsys.readouterr().out