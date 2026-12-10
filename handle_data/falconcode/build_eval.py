"""
handle_data/falconcode/build_eval.py -- FalconCode raw CSVs -> per-student eval-set JSON.

For each target in --target, write one per-student JSON to
    eval/falconcode_<quarter>_<target_q_id>/sets/<student_uuid>.json

Each record carries the student's 5/10/15-min snapshots into the target lab
plus enough metadata for the preprocess + scoring pipeline.

FalconCode-specific notes:
  - "Active minutes" in CS109/CIP5 means edit time between successive
    keystrokes. FalconCode only logs submission events, not edits, so we
    record `target_elapsed_minutes` = (last submission - first submission) in
    minutes. The --min-active filter is applied to that.
  - Each submission has a single `source_code` blob in code_samples.csv keyed
    on code_hash. We resolve hashes by streaming code_samples ONCE per script
    invocation, extracting only the hashes we actually need across all targets
    being built in this run.
  - The dataset stamp `target_quarter` distinguishes the term: course_id=2
    -> sp21, 3 -> fa21, 4 -> sp22. We always set target_pset=None because
    FalconCode problems are flat (no pset concept).

Usage:
    python handle_data/falconcode/build_eval.py --target lsn20_popularnames
    python handle_data/falconcode/build_eval.py \
        --target lsn20_popularnames --target lsn24_education --target lsn15_titanicfares
    python handle_data/falconcode/build_eval.py --target lsn20_popularnames --quarter fa21 --force
"""

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from tqdm import tqdm

csv.field_size_limit(sys.maxsize)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FALCON_DATA_ROOT = PROJECT_ROOT / "data" / "falconcode"
EVAL_ROOT = PROJECT_ROOT / "eval"

# course_id <-> term string. We use term in bucket names.
TERM_TO_COURSE_ID = {"sp21": "2", "fa21": "3", "sp22": "4"}

SNAPSHOT_HORIZONS_MIN = [5, 10, 15]
MIN_ELAPSED_MINUTES = 5.0   # student must have spanned at least this many minutes on target

# Short pretty names for bucket dirs. Keys are the literal FalconCode problem_id;
# values are what the bucket directory is named (`falconcode_<quarter>_<alias>/`).
# If a target is missing from this map we fall back to the raw problem_id.
BUCKET_ALIAS = {
    "lsn20_popularnames": "popularnames",
    "lsn24_education": "education",
    "lsn15_titanicfares": "titanicfares",
}


def parse_ts(s):
    # FalconCode timestamps look like "2021-10-04 21:35:09" (no tz, second resolution)
    return datetime.fromisoformat(s)


def load_runs_for_course(course_id):
    """Return {student_id: [(ts_datetime, problem_id, code_hash), ...sorted...]}
    for one course_id (single pass over runs.csv)."""
    runs_path = FALCON_DATA_ROOT / "falconcode_v1_table_runs.csv"
    by_student = defaultdict(list)
    with open(runs_path) as f:
        for row in csv.DictReader(f):
            if row["course_id"] != course_id:
                continue
            by_student[row["student_id"]].append(
                (parse_ts(row["timestamp"]), row["problem_id"], row["code_hash"])
            )
    for s in by_student:
        by_student[s].sort(key=lambda r: r[0])
    return by_student


def gather_hashes_needed(by_student, targets):
    """Walk every student's run sequence for each target. Collect:
       - the 5/10/15-min snapshot hashes (latest run <= cutoff)
       - ALL run hashes for the student's 7-day pre-target lookback (cross-problem)
       The lookback hashes are needed by preprocess.py later, but we may as well
       collect them here so we only scan code_samples once."""
    needed = set()
    for target_q_id in targets:
        for student_id, runs in by_student.items():
            target_runs = [(ts, h) for ts, p, h in runs if p == target_q_id]
            if not target_runs:
                continue
            t0 = target_runs[0][0]
            t_last = target_runs[-1][0]
            elapsed = (t_last - t0).total_seconds() / 60
            if elapsed < MIN_ELAPSED_MINUTES:
                continue
            # snapshot hashes
            for h_min in SNAPSHOT_HORIZONS_MIN:
                cutoff = t0 + timedelta(minutes=h_min)
                keep = [h for ts, h in target_runs if ts <= cutoff]
                if keep:
                    needed.add(keep[-1])
            # 7-day pre-target lookback hashes (cross-problem)
            win_start = t0 - timedelta(days=7)
            for ts, p, h in runs:
                if p == target_q_id:
                    continue
                if win_start <= ts < t0:
                    needed.add(h)
    return needed


def stream_code_samples(needed_hashes, out_dict, verbose=True):
    """Single scan over code_samples.csv (2.5 GB). Populates out_dict with
    hash -> source_code for every hash we need."""
    csv_path = FALCON_DATA_ROOT / "falconcode_v1_code_samples.csv"
    remaining = set(needed_hashes) - set(out_dict)
    if not remaining:
        return
    if verbose:
        print(f"  scanning code_samples.csv for {len(remaining):,} hashes ...")
    pbar = tqdm(total=len(remaining), desc="code_samples", disable=not verbose)
    with open(csv_path) as f:
        for row in csv.DictReader(f):
            h = row["hash"]
            if h in remaining:
                out_dict[h] = row["source_code"]
                remaining.discard(h)
                pbar.update(1)
                if not remaining:
                    break
    pbar.close()


def build_one_student(student_id, runs, target_q_id, target_quarter, hash_to_src,
                      min_elapsed):
    """Produce a per-student record for one target, or None if filtered."""
    target_runs = [(ts, h) for ts, p, h in runs if p == target_q_id]
    if not target_runs:
        return None
    t0 = target_runs[0][0]
    t_last = target_runs[-1][0]
    elapsed_min = (t_last - t0).total_seconds() / 60
    if elapsed_min < min_elapsed:
        return None

    snapshots = {}
    for h_min in SNAPSHOT_HORIZONS_MIN:
        cutoff = t0 + timedelta(minutes=h_min)
        keep = [(ts, h) for ts, h in target_runs if ts <= cutoff]
        if not keep:
            snapshots[f"{h_min}min"] = None
            continue
        last_ts, last_h = keep[-1]
        snapshots[f"{h_min}min"] = {
            "code": hash_to_src.get(last_h, ""),
            "code_hash": last_h,
            "ts": last_ts.isoformat(),
            "seconds_from_start": round((last_ts - t0).total_seconds(), 1),
        }

    return {
        "user_id": student_id,
        "target_q_id": target_q_id,
        "target_pset": None,
        "target_quarter": target_quarter,
        "target_first_edit_ts": t0.isoformat(),
        "target_elapsed_minutes": round(elapsed_min, 2),
        "n_target_runs": len(target_runs),
        "snapshots": snapshots,
    }


def build_one_target(target_q_id, target_quarter, force, min_elapsed, limit,
                     by_student, hash_to_src, bucket=None):
    if bucket is None:
        alias = BUCKET_ALIAS.get(target_q_id, target_q_id)
        bucket = f"falconcode_{target_quarter}_{alias}"
    out_dir = EVAL_ROOT / bucket / "sets"
    out_dir.mkdir(parents=True, exist_ok=True)

    student_ids = sorted(by_student.keys())
    if limit:
        student_ids = student_ids[:limit]

    already_done = set() if force else {p.stem for p in out_dir.glob("*.json")}

    print(f"\n=== {bucket} ===")
    print(f"  output:         {out_dir}")
    print(f"  students total: {len(student_ids)} (skipping {len(already_done)} already done)")

    n_saved = 0
    n_filtered = 0
    for s in tqdm(student_ids, desc=bucket):
        if s in already_done:
            continue
        rec = build_one_student(s, by_student[s], target_q_id, target_quarter,
                                hash_to_src, min_elapsed)
        if rec is None:
            n_filtered += 1
            continue
        out_path = out_dir / f"{s}.json"
        tmp = out_path.with_suffix(".json.tmp")
        with open(tmp, "w") as f:
            json.dump(rec, f, indent=2)
        tmp.replace(out_path)
        n_saved += 1

    total_qualifying = len(already_done) + n_saved
    print(f"  saved this run: {n_saved}, filtered: {n_filtered}")
    print(f"  total qualifying on disk: {total_qualifying}")
    return bucket


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", action="append", required=True,
                    help="Target problem_id; pass multiple times for multiple buckets in one run.")
    ap.add_argument("--quarter", default="fa21", choices=list(TERM_TO_COURSE_ID),
                    help="FalconCode term (sp21/fa21/sp22). Default fa21.")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--min-active", type=float, default=MIN_ELAPSED_MINUTES,
                    help=f"Min target_elapsed_minutes (default {MIN_ELAPSED_MINUTES}). "
                         f"For FalconCode this is elapsed-time on target, not edit-time.")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    course_id = TERM_TO_COURSE_ID[args.quarter]

    print(f"Loading runs for course_id={course_id} ({args.quarter}) ...")
    by_student = load_runs_for_course(course_id)
    print(f"  loaded {len(by_student):,} students")

    print("Identifying code_hashes needed across all requested targets ...")
    needed = gather_hashes_needed(by_student, args.target)
    print(f"  need {len(needed):,} unique source blobs")

    hash_to_src = {}
    stream_code_samples(needed, hash_to_src)

    for target_q_id in args.target:
        build_one_target(target_q_id, args.quarter, args.force, args.min_active,
                         args.limit, by_student, hash_to_src)


if __name__ == "__main__":
    main()
