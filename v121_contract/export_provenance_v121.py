import csv
import json
import sys
from pathlib import Path

contract_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "./v121_contract")
repo_root = contract_dir.parent
out_csv = contract_dir / "provenance_attribution_v121.csv"
queue_csv = contract_dir / "domain_review_queue_v121.csv"

recon_files = sorted((repo_root / "runs").rglob("axis_c_reconciliation.json"))
if not recon_files:
    print("FAIL: No axis_c_reconciliation.json files found under runs/", file=sys.stderr)
    sys.exit(2)

rows = []
queue_map = {}

for src in recon_files:
    payload = json.loads(src.read_text(encoding="utf-8-sig"))
    rel_src = str(src.relative_to(repo_root))
    case_id = payload.get("case_id", src.parent.name)
    readiness = payload.get("readiness_status", "")
    po = (payload.get("agreement_summary") or {}).get("observed_agreement_po", "")

    for rec in payload.get("study_records", []):
        study_id = rec.get("study_id", "")
        unit_id = rec.get("evidence_unit_id", "")
        flip = bool(rec.get("is_flip_critical", False))
        status = rec.get("status", "")
        coupled = study_id == "STUDY_IFNG_DEFENSE_01"

        row = {
            "study_id": study_id,
            "evidence_unit_id": unit_id,
            "root_scenario_id": case_id,
            "coupling_group_id": "CG_IFNG_DEFENSE_01" if coupled else "",
            "independence_status": "COUPLED_TRIPLE_REVIEW" if coupled else "INDEPENDENT",
            "flip_critical": str(flip).lower(),
            "adjudication_status": status,
            "readiness_status": readiness,
            "observed_agreement_po": po,
            "source_artifact": rel_src,
        }
        rows.append(row)

        if coupled or flip or status != "agreed":
            key = (study_id, unit_id, status, str(flip).lower())
            entry = queue_map.setdefault(
                key,
                {
                    "study_id": study_id,
                    "evidence_unit_id": unit_id,
                    "review_reason": [],
                    "consensus_c": rec.get("consensus_c", ""),
                    "raters": f"{rec.get('rater1_c')},{rec.get('rater2_c')},{rec.get('rater3_c')}",
                    "adjudication_status": status,
                    "readiness_status": readiness,
                    "run_count": 0,
                },
            )
            if coupled and "CROSS_PROFILE_COUPLING" not in entry["review_reason"]:
                entry["review_reason"].append("CROSS_PROFILE_COUPLING")
            if flip and "FLIP_CRITICAL" not in entry["review_reason"]:
                entry["review_reason"].append("FLIP_CRITICAL")
            if status != "agreed" and "CONDITIONAL_ADJUDICATION" not in entry["review_reason"]:
                entry["review_reason"].append("CONDITIONAL_ADJUDICATION")
            entry["run_count"] += 1

attr_fields = [
    "study_id", "evidence_unit_id", "root_scenario_id", "coupling_group_id",
    "independence_status", "flip_critical", "adjudication_status",
    "readiness_status", "observed_agreement_po", "source_artifact",
]
with out_csv.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=attr_fields)
    w.writeheader()
    w.writerows(rows)

queue_rows = [
    {**v, "review_reason": "|".join(v["review_reason"])}
    for v in queue_map.values()
]
queue_fields = [
    "study_id", "evidence_unit_id", "review_reason", "consensus_c",
    "raters", "adjudication_status", "readiness_status", "run_count",
]
with queue_csv.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=queue_fields)
    w.writeheader()
    w.writerows(queue_rows)

print(f"WROTE: {out_csv} ({len(rows)} rows) and {queue_csv} ({len(queue_rows)} deduplicated items)")
