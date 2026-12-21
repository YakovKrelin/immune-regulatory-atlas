from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


VALID_RATING_STATUSES = {
    "completed",
    "not_required_agreed",
    "required_missing",
    "missing_reasoned",
    "placeholder",
}


def load_csv_by_claim(path: Path, rater_label: str) -> dict[str, dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"MISSING_RATER_FILE:{rater_label}:{path}")
    rows: dict[str, dict[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        required = {"claim_id", "reviewer_id", "rater_kind", "score", "rating_status", "missing_reason"}
        missing_cols = required - set(reader.fieldnames or [])
        if missing_cols:
            raise ValueError(f"BAD_RATER_HEADERS:{rater_label}:{sorted(missing_cols)}")
        for idx, row in enumerate(reader, start=2):
            cid = (row.get("claim_id") or "").strip()
            if not cid:
                raise ValueError(f"EMPTY_CLAIM_ID:{rater_label}:line_{idx}")
            if cid in rows:
                raise ValueError(f"DUPLICATE_CLAIM_ID:{rater_label}:{cid}")
            status = (row.get("rating_status") or "").strip()
            if status not in VALID_RATING_STATUSES:
                raise ValueError(f"INVALID_RATING_STATUS:{rater_label}:{cid}:{status}")
            rows[cid] = {k: (v or "").strip() for k, v in row.items()}
    return rows


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    n = len(pairs)
    if n == 0:
        return None
    labels = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    if len(labels) <= 1:
        return 1.0
    agree = sum(1 for a, b in pairs if a == b)
    po = agree / n
    pe = 0.0
    for lbl in labels:
        p1 = sum(1 for a, _ in pairs if a == lbl) / n
        p2 = sum(1 for _, b in pairs if b == lbl) / n
        pe += p1 * p2
    if pe >= 1.0:
        return 1.0
    return (po - pe) / (1.0 - pe)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate blinded raters, evidence map, and coupling groups.")
    parser.add_argument("--fill-sheet", required=True, type=Path)
    parser.add_argument("--evidence-map", required=True, type=Path)
    parser.add_argument("--rater1", required=True, type=Path)
    parser.add_argument("--rater2", required=True, type=Path)
    parser.add_argument("--rater3", required=True, type=Path)
    parser.add_argument("--min-kappa", type=float, default=0.60)
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []

    with args.fill_sheet.open("r", encoding="utf-8", newline="") as fh:
        fill_rows = list(csv.DictReader(fh))
    fill_by_id = {((r.get("claim_id") or "").strip()): r for r in fill_rows if (r.get("claim_id") or "").strip()}

    with args.evidence_map.open("r", encoding="utf-8") as fh:
        ev_doc: dict[str, Any] = json.load(fh)
    claims_map: dict[str, Any] = ev_doc.get("claims") or {}

    r1 = load_csv_by_claim(args.rater1, "rater1")
    r2 = load_csv_by_claim(args.rater2, "rater2")
    r3 = load_csv_by_claim(args.rater3, "rater3")

    if not fill_by_id:
        errors.append("EMPTY_FILL_SHEET_CLAIMS")

    kappa_pairs: list[tuple[str, str]] = []
    coupling_groups: dict[str, set[str]] = defaultdict(set)
    raw_records = 0

    for cid, frow in fill_by_id.items():
        if cid not in claims_map:
            errors.append(f"MISSING_EVIDENCE_MAP_ENTRY:{cid}")
            continue

        c_entry = claims_map[cid]
        ev_records = c_entry.get("evidence_records") or []
        if not ev_records:
            errors.append(f"NO_EVIDENCE_RECORDS:{cid}")

        for ev in ev_records:
            raw_records += 1
            prov = ev.get("provenance") or {}
            if prov.get("is_synthetic_placeholder") is True:
                errors.append(f"SYNTHETIC_PLACEHOLDER:{cid}:{ev.get('evidence_id')}")
            cg = (prov.get("coupling_group_id") or "").strip()
            if not cg:
                cg = f"CG_UNVERIFIED_{cid}"
                warnings.append(f"CONSERVATIVE_COUPLING_GROUP:{cid}:{ev.get('evidence_id')}")
            coupling_groups[cg].add(str(ev.get("evidence_id") or ""))

        try:
            cutoff = datetime.strptime((frow.get("evidence_cutoff") or "").strip(), "%Y-%m-%d").date()
            outcome = datetime.strptime((frow.get("outcome_date") or "").strip(), "%Y-%m-%d").date()
            if cutoff >= outcome:
                errors.append(f"CUTOFF_NOT_BEFORE_OUTCOME:{cid}")
        except ValueError:
            errors.append(f"BAD_DATE_FORMAT:{cid}")

        e1, e2, e3 = r1.get(cid), r2.get(cid), r3.get(cid)
        if not e1 or not e2:
            errors.append(f"MISSING_PRIMARY_BLINDED_RATER:{cid}")
            continue
        if e1["rating_status"] == "placeholder" or e2["rating_status"] == "placeholder":
            errors.append(f"PLACEHOLDER_RATER_STATUS:{cid}")
            continue

        s1, s2 = e1["score"], e2["score"]
        if not s1 or not s2:
            errors.append(f"MISSING_PRIMARY_SCORE:{cid}")
            continue
        kappa_pairs.append((s1, s2))

        if s1 != s2:
            s3 = (e3 or {}).get("score", "")
            st3 = (e3 or {}).get("rating_status", "")
            if not s3 or st3 in {"", "required_missing", "placeholder"}:
                errors.append(f"REQUIRED_RATER3_MISSING_ON_DISAGREEMENT:{cid}:{s1}_vs_{s2}")
        else:
            if e3 and e3.get("rating_status") == "required_missing":
                errors.append(f"INVALID_RATER3_STATUS_ON_AGREEMENT:{cid}")

    kappa = cohen_kappa(kappa_pairs)
    n_eff = len(coupling_groups)
    if kappa is None or kappa < args.min_kappa:
        errors.append(f"KAPPA_BELOW_THRESHOLD:{kappa}:min={args.min_kappa}")

    summary = {
        "claims_checked": len(fill_by_id),
        "raw_evidence_records": raw_records,
        "n_eff_coupling_groups": n_eff,
        "cohen_kappa_r1_r2": None if kappa is None else round(kappa, 4),
        "warnings": warnings,
        "errors": errors,
        "gate_status": "PASS" if not errors else "LOCKED",
    }
    print(json.dumps(summary, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
