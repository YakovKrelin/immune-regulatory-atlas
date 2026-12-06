from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from rules_loader import load_rules_bundle
RULE_SET_PREFIXES: dict[str, str] = {
    "inflammation_core_rules": "INF_",
    "interferon_response_rules": "IFN_",
    "tnf_nfkb_rules": "TNF_",
    "il1_inflammasome_rules": "IL1_",
    "hypoxia_metabolic_stress_rules": "HYP_",
    "cell_composition_rules": "CEL_",
    "antigen_presentation_rules": "APG_",
    "immune_regulation_rules": "REG_",
}

ID_LINE_RE = re.compile(
    r"^(\s*(?:-\s*)?(?:id|rule_id|hypothesis_id|conflict_id|measurement_id|limitation_id|program_id)\s*:\s*)(.+?)\s*$"
)


def _split_value_and_comment(raw_val: str) -> tuple[str, str]:
    in_single = False
    in_double = False
    escaped = False

    for idx, ch in enumerate(raw_val):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx > 0 and raw_val[idx - 1].isspace():
                return raw_val[:idx].rstrip(), raw_val[idx:]

    return raw_val.strip(), ""


def _strip_double_wrapped_quotes(token: str) -> tuple[str, bool]:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
        outer_q = token[0]
        inner = token[1:-1]
        if len(inner) >= 2 and inner[0] == inner[-1] and inner[0] in ("'", '"'):
            inner_q = inner[0]
            core = inner[1:-1]
            if outer_q not in core:
                return f"{inner_q}{core}{inner_q}", True
    return token, False


def fix_quotes_in_file(yaml_path: Path, dry_run: bool = False) -> int:
    original_text = yaml_path.read_text(encoding="utf-8")
    lines = original_text.splitlines(keepends=True)
    changed_count = 0
    new_lines: list[str] = []

    for line in lines:
        line_ending = ""
        body = line
        if line.endswith("\r\n"):
            line_ending = "\r\n"
            body = line[:-2]
        elif line.endswith("\n"):
            line_ending = "\n"
            body = line[:-1]

        match = ID_LINE_RE.match(body)
        if match:
            prefix, rhs = match.group(1), match.group(2)
            val_part, comment_part = _split_value_and_comment(rhs)
            cleaned_val, was_changed = _strip_double_wrapped_quotes(val_part)
            if was_changed:
                changed_count += 1
                comment_suffix = f" {comment_part}" if comment_part else ""
                body = f"{prefix}{cleaned_val}{comment_suffix}"

        new_lines.append(f"{body}{line_ending}")

    if changed_count > 0 and not dry_run:
        yaml_path.write_text("".join(new_lines), encoding="utf-8")

    return changed_count


def fix_quotes_across_rule_sets(sets_dir: Path, dry_run: bool = False) -> dict[Path, int]:
    updates: dict[Path, int] = {}
    for rs_name in RULE_SET_PREFIXES:
        rs_dir = sets_dir / rs_name
        if not rs_dir.exists():
            continue
        for yaml_path in sorted(rs_dir.iterdir()):
            if yaml_path.is_file() and yaml_path.suffix.lower() in (".yaml", ".yml"):
                count = fix_quotes_in_file(yaml_path, dry_run=dry_run)
                if count > 0:
                    updates[yaml_path] = count
    return updates


def get_val(obj: Any, *keys: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        for k in keys:
            if k in obj and obj[k] is not None:
                return obj[k]
        return default
    for k in keys:
        if hasattr(obj, k):
            val = getattr(obj, k)
            if val is not None:
                return val
    return default


def as_items(container: Any) -> list[Any]:
    if container is None:
        return []
    if isinstance(container, Mapping):
        return list(container.values())
    if isinstance(container, (list, tuple, set)):
        return list(container)
    return [container]


def clean_id(val: Any) -> str:
    s = str(val).strip()
    while len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        s = s[1:-1].strip()
    return s


def as_str_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, (list, tuple, set)):
        out: list[str] = []
        for x in val:
            if x is not None:
                if isinstance(x, Mapping):
                    extracted = get_val(x, "id", "rule_id", "hypothesis_id", "target", "target_id")
                    if extracted is not None:
                        out.append(clean_id(extracted))
                else:
                    out.append(clean_id(x))
        return out
    return [clean_id(val)]


def _get_side_raw(conflict_obj: Any, side_name: str) -> Any:
    side_obj = get_val(conflict_obj, side_name)
    if side_obj is None:
        raw_obj = get_val(conflict_obj, "raw")
        side_obj = get_val(raw_obj, side_name)
    return side_obj


def _extract_side_hypothesis(conflict_obj: Any, side_name: str) -> str | None:
    side_obj = _get_side_raw(conflict_obj, side_name)
    if side_obj is None:
        return None
    if isinstance(side_obj, str):
        return clean_id(side_obj) or None
    val = get_val(side_obj, "hypothesis", "hypothesis_id", "id", "claim", "target")
    return clean_id(val) if val is not None else None


def collect_condition_programs(rule_obj: Any) -> list[str]:
    found: list[str] = []
    for cond_key in ("when_all", "when_any", "conditions", "clauses"):
        conds = get_val(rule_obj, cond_key, default=()) or ()
        if isinstance(conds, Mapping):
            conds = [conds]
        for c in conds:
            prog = get_val(c, "program", "program_id")
            if prog is not None:
                found.append(clean_id(prog))
    return found


def audit_rule_sets(sets_dir: Path) -> list[tuple[str, str, str]]:
    findings: list[tuple[str, str, str]] = []

    seen_ids: dict[str, dict[str, list[str]]] = {
        "rules": defaultdict(list),
        "hypotheses": defaultdict(list),
        "conflicts": defaultdict(list),
        "measurements": defaultdict(list),
        "limitations": defaultdict(list),
    }

    for rs_name, prefix in RULE_SET_PREFIXES.items():
        bundle = load_rules_bundle(sets_dir / rs_name)

        rules = as_items(get_val(bundle, "rules"))
        hypotheses = as_items(get_val(bundle, "hypotheses"))
        conflicts = as_items(get_val(bundle, "conflicts"))
        meas_list = as_items(get_val(bundle, "discriminating_measurements", "measurements"))
        limitations = as_items(get_val(bundle, "limitations"))
        programs_raw = get_val(bundle, "programs", default={}) or {}

        rule_ids = [clean_id(v) for r in rules if (v := get_val(r, "rule_id", "id"))]
        hyp_ids = [clean_id(v) for h in hypotheses if (v := get_val(h, "hypothesis_id", "id"))]
        conf_ids = [clean_id(v) for c in conflicts if (v := get_val(c, "conflict_id", "id"))]
        meas_ids = [clean_id(v) for m in meas_list if (v := get_val(m, "measurement_id", "id"))]
        lim_ids = [clean_id(v) for l in limitations if (v := get_val(l, "limitation_id", "id"))]

        if isinstance(programs_raw, Mapping):
            prog_ids = {clean_id(k) for k in programs_raw.keys()}
        else:
            prog_ids = {
                clean_id(v)
                for p in as_items(programs_raw)
                if (v := get_val(p, "id", "program_id", "name"))
            }

        for kind, ids in [
            ("rules", rule_ids),
            ("hypotheses", hyp_ids),
            ("conflicts", conf_ids),
            ("measurements", meas_ids),
            ("limitations", lim_ids),
        ]:
            for ident in ids:
                seen_ids[kind][ident].append(rs_name)
                if not ident.startswith(prefix):
                    findings.append((rs_name, f"{kind}:{ident}", f"ID does not start with expected prefix '{prefix}'"))

        rule_id_set = set(rule_ids)
        hyp_id_set = set(hyp_ids)
        lim_id_set = set(lim_ids)

        referenced_rules: set[str] = set()

        for r in rules:
            rid = clean_id(get_val(r, "rule_id", "id", default="<unknown>"))
            for h_ref in as_str_list(get_val(r, "supports_hypotheses", "hypotheses", "hypothesis_ids")):
                if h_ref not in hyp_id_set:
                    findings.append((rs_name, f"rule:{rid}", f"unknown hypothesis '{h_ref}' in supports_hypotheses"))
            for p_ref in collect_condition_programs(r):
                if p_ref not in prog_ids:
                    findings.append((rs_name, f"rule:{rid}", f"unknown program '{p_ref}' in rule condition"))
            lim_ref = get_val(r, "attach_limitation")
            if lim_ref is not None and clean_id(lim_ref) not in lim_id_set:
                findings.append((rs_name, f"rule:{rid}", f"unknown limitation '{clean_id(lim_ref)}' in attach_limitation"))

        for h in hypotheses:
            hid = clean_id(get_val(h, "hypothesis_id", "id", default="<unknown>"))
            sup_rules = as_str_list(get_val(h, "supporting_rules", "rules", "rule_ids"))
            if not sup_rules:
                findings.append((rs_name, f"hypothesis:{hid}", "zero supporting_rules"))
            for r_ref in sup_rules:
                referenced_rules.add(r_ref)
                if r_ref not in rule_id_set:
                    findings.append((rs_name, f"hypothesis:{hid}", f"unknown rule '{r_ref}' in supporting_rules"))
            for ch_ref in as_str_list(get_val(h, "conflicting_hypotheses", "conflicts_with")):
                if ch_ref not in hyp_id_set:
                    findings.append((rs_name, f"hypothesis:{hid}", f"unknown hypothesis '{ch_ref}' in conflicting_hypotheses"))
            for p_ref in as_str_list(get_val(h, "programs", "program_ids")):
                if p_ref not in prog_ids:
                    findings.append((rs_name, f"hypothesis:{hid}", f"unknown program '{p_ref}' in programs"))

        for rid in rule_ids:
            if rid not in referenced_rules:
                findings.append((rs_name, f"rule:{rid}", "unreferenced by any hypothesis supporting_rules"))

        for c in conflicts:
            cid = clean_id(get_val(c, "conflict_id", "id", default="<unknown>"))
            kind = str(get_val(c, "kind") or get_val(get_val(c, "raw"), "kind") or "")
            raw_obj = get_val(c, "raw")
            within_prog = bool(get_val(c, "within_program") or get_val(raw_obj, "within_program"))
            on_mixed_dir = bool(get_val(c, "on_mixed_directions") or get_val(raw_obj, "on_mixed_directions"))
            has_sides = _get_side_raw(c, "left") is not None or _get_side_raw(c, "right") is not None

            target_mode = get_val(c, "target_mode") or get_val(raw_obj, "target_mode")
            rationale = get_val(c, "rationale") or get_val(raw_obj, "rationale")
            if not target_mode or not str(target_mode).strip():
                findings.append((rs_name, f"conflict:{cid}", "missing or empty target_mode"))
            if not rationale or not str(rationale).strip():
                findings.append((rs_name, f"conflict:{cid}", "missing or empty rationale"))

            if has_sides or kind == "hypothesis_opposition" or (not within_prog and not on_mixed_dir and kind != "partial_marker_conflict"):
                left_s = _extract_side_hypothesis(c, "left")
                right_s = _extract_side_hypothesis(c, "right")

                if not left_s:
                    findings.append((rs_name, f"conflict:{cid}.left", "missing left hypothesis"))
                elif left_s not in hyp_id_set:
                    findings.append((rs_name, f"conflict:{cid}.left", f"unknown hypothesis '{left_s}'"))

                if not right_s:
                    findings.append((rs_name, f"conflict:{cid}.right", "missing right hypothesis"))
                elif right_s not in hyp_id_set:
                    findings.append((rs_name, f"conflict:{cid}.right", f"unknown hypothesis '{right_s}'"))

                if left_s and right_s and left_s == right_s:
                    findings.append((rs_name, f"conflict:{cid}", f"self-conflict on '{left_s}'"))

        for m in meas_list:
            mid = clean_id(get_val(m, "measurement_id", "id", default="<unknown>"))
            disc = as_str_list(get_val(m, "discriminates", "discriminates_hypotheses", "hypotheses"))
            distinct_disc = list(dict.fromkeys(disc))
            if len(distinct_disc) < 2:
                findings.append(
                    (rs_name, f"measurement:{mid}", f"fewer than 2 distinct hypotheses in discriminates: {distinct_disc}")
                )
            for h_ref in distinct_disc:
                if h_ref not in hyp_id_set:
                    findings.append((rs_name, f"measurement:{mid}", f"unknown hypothesis '{h_ref}' in discriminates"))

        for lim in limitations:
            lid = clean_id(get_val(lim, "limitation_id", "id", default="<unknown>"))
            code_val = get_val(lim, "code")
            text_val = get_val(lim, "text")
            if not code_val or not str(code_val).strip():
                findings.append((rs_name, f"limitation:{lid}", "missing or empty code"))
            if not text_val or not str(text_val).strip():
                findings.append((rs_name, f"limitation:{lid}", "missing or empty text"))

    for kind, id_map in seen_ids.items():
        for ident, bundles in id_map.items():
            if len(bundles) > 1:
                findings.append(("ALL", f"{kind}:{ident}", f"duplicate ID across bundles {bundles}"))

    return findings


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit and optionally normalize IDs across the 8 Immune Regulatory Atlas rule sets.")
    parser.add_argument(
        "--fix-quotes",
        action="store_true",
        help="Strip double-wrapped outer quotes (e.g. \"'INF_H001'\") from ID fields in rule-set YAML files before auditing.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report quote fixes that would be made without writing changes to disk (used with --fix-quotes).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = Path(__file__).resolve().parent.parent
    sets_dir = repo_root / "rules" / "sets"

    if args.fix_quotes:
        updates = fix_quotes_across_rule_sets(sets_dir, dry_run=args.dry_run)
        mode_label = "DRY-RUN QUOTE FIXES" if args.dry_run else "APPLIED QUOTE FIXES"
        total_fixes = sum(updates.values())
        print(f"{mode_label}: {total_fixes} ID line(s) across {len(updates)} file(s).")
        for file_path, count in updates.items():
            print(f"  {file_path.relative_to(repo_root)}: {count}")

    findings = audit_rule_sets(sets_dir)
    if findings:
        print(f"\nAUDIT FAILED ({len(findings)} findings):")
        for rs_name, target, msg in findings:
            print(f"  [{rs_name}] {target}: {msg}")
        return 1

    print("\nAUDIT PASSED: All 8 rule sets passed ID, prefix, cross-reference, and structural checks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
