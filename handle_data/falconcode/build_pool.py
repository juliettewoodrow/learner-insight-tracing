"""
handle_data/falconcode/build_pool.py -- build the sp21 ICL support pools.

Each FalconCode fa21 eval bucket has a corresponding support pool of sp21
students who worked on the SAME target problem. Same convention as
handle_data/cs109/build_pool.py:

    eval/falconcode_sp21_pool_<target_q_id>/
        dataset.json (kind="support")
        sets/<uid>.json
        preprocessed/<uid>.json
        preprocessed/_index.json     (minimal; ICL z_params left None)

ICL methods (icl_similar etc.) can retrieve neighbors with apples-to-apples
target snapshots. cpp + fast_rubric_snapshot_only don't actually consume
the pool, but we build it anyway so the dataset.json `support_set` pointer
on the fa21 buckets resolves to something real and so the pipeline stays
forward-compatible.

Reuses build_eval and preprocess.

Usage:
    python handle_data/falconcode/build_pool.py --target lsn20_popularnames
    python handle_data/falconcode/build_pool.py \\
        --target lsn20_popularnames --target lsn24_education --target lsn15_titanicfares
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))   # make `handle_data.*` importable when run as a script

from handle_data.falconcode import build_eval, preprocess

EVAL_ROOT = PROJECT_ROOT / "eval"


def write_minimal_index(bucket):
    """Write preprocessed/_index.json -- mirrors cs109/build_pool.py's stub.
    z_params + population_stats_blob are left None and will be populated when
    FalconCode ICL gets wired."""
    preproc = EVAL_ROOT / bucket / "preprocessed"
    if not preproc.exists():
        return
    target_uids = []
    n_total = 0
    for f in sorted(preproc.glob("*.json")):
        if f.name.startswith("_"):
            continue
        n_total += 1
        rec = json.load(open(f))
        snaps = rec.get("snapshots") or {}
        if any(snaps.get(k) for k in ("5min", "10min", "15min")):
            target_uids.append(rec["user_id"])

    index = {
        "kind": "falconcode_sp21_pool_index",
        "bucket": bucket,
        "built_ts": datetime.now(timezone.utc).isoformat(),
        "n_total": n_total,
        "n_with_target": len(target_uids),
        "target_uids": sorted(target_uids),
        "activity_dims": ["narrative_char_count", "sampled_code_count",
                          "n_unique_questions"],
        "z_params": None,
        "population_stats_blob": None,
    }
    out = preproc / "_index.json"
    tmp = out.with_suffix(".json.tmp")
    with open(tmp, "w") as f:
        json.dump(index, f, indent=2)
    tmp.replace(out)
    print(f"  wrote {out}  (n_total={n_total}, n_with_target={len(target_uids)})")


def write_dataset_json(bucket, target_q_id, support_quarter):
    """Write the pool bucket's dataset.json with kind='support'."""
    out = EVAL_ROOT / bucket / "dataset.json"
    cfg = {
        "version": 1,
        "course": "falconcode_cs110",
        "course_label": f"USAFA CS110 ({support_quarter}, FalconCode v1) -- "
                        f"support pool for {target_q_id}",
        "kind": "support",
        "target_q_id": target_q_id,
        "target_pset": None,
        "target_quarter": support_quarter,
        "lookback_days": 7,
        "snapshot_horizons_min": [5, 10, 15],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        json.dump(cfg, f, indent=2)
    print(f"  wrote {out}")


def build_one(target_q_id, support_quarter, force, min_active, limit,
              by_student, hash_to_src):
    bucket = f"falconcode_{support_quarter}_pool_{target_q_id}"
    print(f"\n--- support pool {bucket} ---")

    # 1) sets/<uid>.json with snapshots
    build_eval.build_one_target(
        target_q_id=target_q_id,
        target_quarter=support_quarter,
        force=force,
        min_elapsed=min_active,
        limit=limit,
        by_student=by_student,
        hash_to_src=hash_to_src,
        bucket=bucket,
    )

    # 2) preprocess every saved set into a narrative
    sets_dir = EVAL_ROOT / bucket / "sets"
    set_files = sorted(sets_dir.glob("*.json"))
    if limit:
        set_files = set_files[:limit]
    if not set_files:
        print(f"  no set files; aborting pool build for {bucket}")
        return

    # Build the lookback-hash set for preprocessing (cross-problem 7-day window).
    print(f"  loading problem metadata for narrative rendering ...")
    problem_type = preprocess.load_problem_meta()

    # Pull lookback hashes for preprocessing -- same logic as preprocess.main but
    # using the in-memory by_student we already have.
    from datetime import timedelta
    print(f"  identifying lookback hashes needed for preprocess ...")
    needed = set()
    for f in set_files:
        rec = json.load(open(f))
        uid = rec["user_id"]
        t0 = preprocess.parse_ts(rec["target_first_edit_ts"])
        win_start = t0 - timedelta(days=preprocess.LOOKBACK_DAYS)
        for r in by_student.get(uid, []):
            ts, pid, h = r
            if pid == target_q_id:
                continue
            if win_start <= ts < t0:
                needed.add(h)
    # Pull just what we don't already have cached
    missing = needed - set(hash_to_src.keys())
    if missing:
        print(f"  fetching {len(missing):,} additional lookback source blobs from code_samples ...")
        # Reuse the streaming helper from build_eval
        build_eval.stream_code_samples(missing, hash_to_src)
    else:
        print(f"  all {len(needed):,} lookback hashes already in cache.")

    # Convert by_student's tuple format to dict format that preprocess expects
    by_student_dicts = {}
    for s, runs in by_student.items():
        by_student_dicts[s] = [
            {"ts": ts, "problem_id": pid, "code_hash": h, "score": ""}
            for ts, pid, h in runs
        ]

    counts = {"ok": 0, "skipped": 0, "missing_runs": 0}
    for f in set_files:
        status, _ = preprocess.preprocess_one(
            f, by_student_dicts, hash_to_src, problem_type, force,
        )
        counts[status] = counts.get(status, 0) + 1
    print(f"  preprocess: ok={counts.get('ok', 0)} skipped={counts.get('skipped', 0)} "
          f"missing_runs={counts.get('missing_runs', 0)}")

    # 3) Write dataset.json and _index.json
    write_dataset_json(bucket, target_q_id, support_quarter)
    write_minimal_index(bucket)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", action="append", required=True,
                    help="Target problem_id; pass multiple times for multiple pools.")
    ap.add_argument("--quarter", default="sp21", choices=["sp21", "fa21", "sp22"],
                    help="Source quarter for the support pool (default: sp21 -- the "
                         "cohort that shares the same problem IDs with fa21).")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--min-active", type=float, default=build_eval.MIN_ELAPSED_MINUTES)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    course_id = build_eval.TERM_TO_COURSE_ID[args.quarter]

    # Single scan of runs.csv for the support quarter
    print(f"Loading runs for course_id={course_id} ({args.quarter}) ...")
    by_student = build_eval.load_runs_for_course(course_id)
    print(f"  loaded {len(by_student):,} students")

    # Collect every code_hash we will need across all targets in this run
    # (target snapshot hashes + 7-day lookback hashes). Single big scan of
    # code_samples.csv at the end.
    print("Identifying code_hashes needed across all requested targets ...")
    needed = build_eval.gather_hashes_needed(by_student, args.target)
    print(f"  need {len(needed):,} unique source blobs")

    hash_to_src = {}
    build_eval.stream_code_samples(needed, hash_to_src)

    for target_q_id in args.target:
        build_one(target_q_id, args.quarter, args.force, args.min_active, args.limit,
                  by_student, hash_to_src)


if __name__ == "__main__":
    main()
