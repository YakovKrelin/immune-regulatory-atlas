"""Repo-native V121.1 gate check for local runs and CI."""

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VECTORS_PATH = ROOT / "v121_contract" / "golden_vectors_v121.json"
ROOT_CSV = ROOT / "ifng_v121_audit_scenarios.csv"
NORM_CSV = ROOT / "audits" / "responsible_studies_root_only.csv"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_vectors() -> None:
    if not VECTORS_PATH.exists():
        raise SystemExit(f"FAIL: missing {VECTORS_PATH}")
    data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    total = sum(len(v) for v in data.get("groups", {}).values())
    if total != 130:
        raise SystemExit(f"FAIL: expected 130 golden vectors, got {total}")
    print(f"PASS: golden_vectors_v121.json ({total} vectors, sha256={sha256_file(VECTORS_PATH)[:16]}...)")


CONTRACT_PROVENANCE_CSV = ROOT / "v121_contract" / "provenance_attribution_v121.csv"


def check_provenance_reconciliation() -> None:
    if not ROOT_CSV.exists() or not NORM_CSV.exists():
        if CONTRACT_PROVENANCE_CSV.exists() and CONTRACT_PROVENANCE_CSV.stat().st_size > 0:
            with CONTRACT_PROVENANCE_CSV.open("r", encoding="utf-8-sig", newline="") as f:
                attr_rows = sum(1 for _ in csv.DictReader(f))
            print(
                f"ADVISORY: legacy root/normalized provenance CSVs absent; "
                f"found {CONTRACT_PROVENANCE_CSV.relative_to(ROOT)} ({attr_rows} rows)"
            )
            return
        raise SystemExit("FAIL: missing root or normalized provenance CSV")
    with ROOT_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        root_rows = list(csv.DictReader(f))
    multi_count = sum(1 for r in root_rows if "," in (r.get("ResponsibleStudy") or ""))
    expected_norm = len(root_rows) - multi_count + (multi_count * 3)
    with NORM_CSV.open("r", encoding="utf-8", newline="") as f:
        norm_rows = list(csv.DictReader(f))
    if len(norm_rows) != expected_norm:
        raise SystemExit(
            f"FAIL: provenance count mismatch (root={len(root_rows)}, multi={multi_count}, expected={expected_norm}, actual={len(norm_rows)})"
        )
    print(f"PASS: provenance reconciled ({len(root_rows)} root -> {len(norm_rows)} attribution rows)")


def main() -> int:
    check_vectors()
    check_provenance_reconciliation()
    return 0


if __name__ == "__main__":
    sys.exit(main())
