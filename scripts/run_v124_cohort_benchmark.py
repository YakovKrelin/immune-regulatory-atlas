from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

MODELS = ("8+8", "v121.1", "v122.3")
DISPOSITIONS = (
    "BLOCKED_DATA_ERROR",
    "BLOCKED_UNRESOLVED_CONFLICT",
    "CONTEXT_DEPENDENT_FLIP",
    "MECHANISM_CANDIDATE",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def run_scorer(python_exe: Path, repo_root: Path, scoring_input: Path) -> dict:
    script = repo_root / "scripts" / "score_observations.py"
    proc = subprocess.run(
        [str(python_exe), str(script), "--input", str(scoring_input)],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return {
        "returncode": proc.returncode,
        "stdout_json": json.loads(proc.stdout) if proc.returncode == 0 and proc.stdout.strip() else None,
        "stderr": proc.stderr.strip(),
    }


def run_engine_cli(python_exe: Path, repo_root: Path, engine_input: Path) -> dict:
    proc = subprocess.run(
        [str(python_exe), "-m", "hypothesis_engine_v0_1.cli", str(engine_input), "--json", "--no-strict"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return {
        "returncode": proc.returncode,
        "stdout_json": json.loads(proc.stdout) if proc.returncode == 0 and proc.stdout.strip() else None,
        "stderr": proc.stderr.strip(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run v124 frozen-cohort benchmark with adapter hooks.")
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--python-exe", type=Path, default=Path(sys.executable))
    parser.add_argument("--scoring-inputs-dir", type=Path, default=None)
    parser.add_argument("--engine-inputs-dir", type=Path, default=None)
    parser.add_argument("--quarantine-mechanism-candidates", action="store_true")
    args = parser.parse_args(argv)

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    slices = manifest.get("cohort_slices", [])
    quarantined: list[str] = []
    slice_records: list[dict] = []

    for entry in slices:
        fp = args.repo_root / entry["path"]
        actual = sha256_file(fp)
        if actual != entry["sha256"].lower():
            raise RuntimeError(f"Hash mismatch for {entry['path']}: {actual} != {entry['sha256']}")

        rows = [json.loads(line) for line in fp.read_text(encoding="utf-8").splitlines() if line.strip()]
        slice_id = entry["slice_id"]
        is_candidate = any(r.get("status_label") == "candidate" for r in rows)
        if args.quarantine_mechanism_candidates and is_candidate:
            quarantined.append(slice_id)

        layer0_axes = [
            {"primary": r.get("axis_8plus8_primary"), "secondary": r.get("axis_8plus8_secondary")}
            for r in rows
        ]

        scoring_res = None
        if args.scoring_inputs_dir is not None:
            cand = args.scoring_inputs_dir / f"{slice_id}.json"
            if cand.exists():
                scoring_res = run_scorer(args.python_exe, args.repo_root, cand)

        engine_res = None
        if args.engine_inputs_dir is not None:
            cand = args.engine_inputs_dir / f"{slice_id}.json"
            if cand.exists():
                engine_res = run_engine_cli(args.python_exe, args.repo_root, cand)

        slice_records.append(
            {
                "slice_id": slice_id,
                "rows": len(rows),
                "sha256": actual,
                "quarantined": bool(args.quarantine_mechanism_candidates and is_candidate),
                "layer0_8plus8_axes": layer0_axes,
                "model_runs": {
                    "8+8": {"mode": "layer0_axis_anchor", "status": "recorded"},
                    "v121.1": {"mode": "score_observations_adapter", "status": "executed" if scoring_res else "anchor_not_wired", "run": scoring_res},
                    "v122.3": {"mode": "hypothesis_engine_cli_adapter", "status": "executed" if engine_res else "anchor_not_wired", "run": engine_res},
                },
            }
        )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    receipt = {
        "manifest_status": manifest.get("status"),
        "models": list(MODELS),
        "verified_slices": len(slice_records),
        "quarantine_mechanism_candidates": bool(args.quarantine_mechanism_candidates),
        "quarantined_slice_count": len(quarantined),
        "quarantined_slices": quarantined,
        "dispositions": list(DISPOSITIONS),
        "slices": slice_records,
    }
    (args.out_dir / "v124_benchmark_receipt.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
