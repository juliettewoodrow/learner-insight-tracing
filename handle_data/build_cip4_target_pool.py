"""
build_cip4_target_pool.py -- Parameterized CIP4 retrieval pool builder.

Forked from handle_data/build_cip4_pool.py (which is khansole-specific).
Builds a per-target CIP4 support pool for ICL methods working on a CIP5
bucket whose target assignment is NOT khansole.

For each CIP4 student that has a code-log CSV in data/code_logs/cip4/:
  1. Look for activity on --target-q-id (e.g. quizzlet, stonemason).
     If present, anchor on their TARGET start, window 7 days STRICTLY
     before. This matches the CIP5 query distribution AND prevents the
     student's own target-attempt code from leaking into the retrieval
     narrative.
     Students without target activity get no snapshots and are EXCLUDED
     from the pool (they're not useful as ICL exemplars for that target).
  2. Sample one code snapshot per minute per assn_id from the windowed
     period.
  3. Add visit-log rows in the same window.
  4. Build a text narrative.
  5. Extract target snapshots at 5/10/15 min from their target start.
  6. Record activity counts for similarity matching.

Then writes _index.json with z-score params, list of pool-eligible uids,
and a small population_stats text blob.

Output:
    eval/cip4_<target>_pool/preprocessed/<uid>.json
        {user_id, narrative, narrative_char_count, sampled_code_count,
         visit_count, n_unique_assns, n_total_code_rows, ...,
         snapshots: {"5min"|"10min"|"15min": {code, ts}|None},
         target_q_id, target_start_ts, target_active_minutes}
    eval/cip4_<target>_pool/preprocessed/_index.json
        {z_params, target_uids, population_stats_blob, n_with_target, ...}

Idempotent. --force re-does everyone.

Usage:
    python handle_data/build_cip4_target_pool.py --target quizzlet
    python handle_data/build_cip4_target_pool.py --target stonemason --workers 6
"""

import argparse
import csv
import json
import multiprocessing
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tqdm import tqdm

csv.field_size_limit(sys.maxsize)

PROJECT_ROOT  = Path(__file__).resolve().parent.parent
CODE_LOGS_DIR = PROJECT_ROOT / "data" / "code_logs"   / "cip4"
VISIT_LOGS_DIR = PROJECT_ROOT / "data" / "visit_logs_data" / "cip4"

SNAPSHOT_INTERVAL_SECONDS = 60
WINDOW_DAYS = 7

TARGET_SNAPSHOTS_MIN = [5, 10, 15]
IDLE_GAP_MINUTES = 5
MIN_TARGET_ACTIVE_MIN = 2

# Activity-vector dimensions for similarity. Order matters; z-score params
# in _index.json use this same order.
ACTIVITY_DIMS = ["narrative_char_count", "sampled_code_count",
                 "visit_count", "n_unique_assns"]


# -------------------------------------------------------------------- helpers

def parse_ts(s):
    if not s:
        return None
    s = s.strip()
    try:
        if s.endswith("Z"):
            return datetime.fromisoformat(s[:-1]).replace(tzinfo=timezone.utc)
        return datetime.fromisoformat(s).astimezone(timezone.utc)
    except ValueError:
        return None


def sample_code_snapshots(code_entries):
    by_assn = {}
    for e in code_entries:
        by_assn.setdefault(e.get("assn_id", "unknown"), []).append(e)
    kept = []
    for entries in by_assn.values():
        entries.sort(key=lambda x: x["_ts"])
        last_kept_ts = None
        for entry in entries:
            ts = entry["_ts"]
            if last_kept_ts is None or (ts - last_kept_ts).total_seconds() >= SNAPSHOT_INTERVAL_SECONDS:
                kept.append(entry)
                last_kept_ts = ts
    kept.sort(key=lambda x: x["_ts"])
    return kept


def format_narrative(user_id, sampled_code, visit_entries, target_q_id):
    events = []
    for e in sampled_code:
        events.append({"ts": e["_ts"].isoformat(), "kind": "code",
                       "assn": e.get("assn_id", "unknown"),
                       "code": e.get("code", "")})
    for v in visit_entries:
        events.append({"ts": v["_ts"].isoformat(), "kind": "visit",
                       "path": v.get("path", "")})
    events.sort(key=lambda x: x["ts"])

    period_str = f"7 days before this student attempted {target_q_id}"
    lines = [f"=== Activity log for student {user_id} (CIP4) ===",
             f"Period: {period_str}", ""]
    current_date = None
    for ev in events:
        date_str = ev["ts"][:10]
        if date_str != current_date:
            current_date = date_str
            lines.append(f"--- {current_date} ---")
            lines.append("")
        time_str = ev["ts"][11:19]
        if ev["kind"] == "visit":
            lines.append(f"[{time_str}] Visited: {ev['path']}")
        else:
            lines.append(f"[{time_str}] Working on: {ev['assn']}")
            lines.append("```")
            lines.append(ev["code"])
            lines.append("```")
        lines.append("")
    return "\n".join(lines)


def extract_target(all_code, target_q_id):
    """Find target rows, pick snapshots at 5/10/15 min, compute active minutes.
    Returns (snapshots_dict, start_ts_iso, active_minutes) or (None, None, None)
    if no usable target activity."""
    rows = [r for r in all_code if r.get("assn_id") == target_q_id]
    if len(rows) < 2:
        return None, None, None
    rows.sort(key=lambda r: r["_ts"])
    start_ts = rows[0]["_ts"]

    gap_limit_sec = IDLE_GAP_MINUTES * 60
    active_seconds = 0.0
    for i in range(len(rows) - 1):
        gap = (rows[i + 1]["_ts"] - rows[i]["_ts"]).total_seconds()
        if gap > gap_limit_sec:
            continue
        if rows[i + 1].get("code", "") != rows[i].get("code", ""):
            active_seconds += gap
    active_minutes = active_seconds / 60
    if active_minutes < MIN_TARGET_ACTIVE_MIN:
        return None, None, None

    snapshots = {}
    for tmin in TARGET_SNAPSHOTS_MIN:
        target_sec = tmin * 60
        best, best_diff = None, None
        for r in rows:
            offset = (r["_ts"] - start_ts).total_seconds()
            diff = abs(offset - target_sec)
            if diff > tmin * 60:
                continue
            if best_diff is None or diff < best_diff:
                best, best_diff = r, diff
        if best is None:
            snapshots[f"{tmin}min"] = None
        else:
            snapshots[f"{tmin}min"] = {
                "code": best.get("code", ""),
                "ts":   best["_ts"].isoformat(),
                "seconds_from_start": round((best["_ts"] - start_ts).total_seconds(), 1),
            }

    return snapshots, start_ts.isoformat(), round(active_minutes, 2)


# ---------------------------------------------------------- per-student work
# multiprocessing.Pool needs a top-level worker; we close over target_q_id
# and output_dir via a tuple-arg wrapper.

def process_student_arg(args):
    csv_path_str, target_q_id = args
    csv_path = Path(csv_path_str)
    user_id  = csv_path.stem
    try:
        all_code = []
        with open(csv_path, newline="") as f:
            for row in csv.DictReader(f):
                ts = parse_ts(row.get("lastUpdated") or row.get("lastEdit"))
                if ts is None:
                    continue
                row["_ts"] = ts
                all_code.append(row)
        if len(all_code) < 2:
            return None

        all_code.sort(key=lambda r: r["_ts"])

        target_snaps, target_start_iso, target_minutes = extract_target(
            all_code, target_q_id,
        )
        if target_start_iso is None:
            return None  # exclude students without target activity

        anchor = parse_ts(target_start_iso)
        window_start = anchor - timedelta(days=WINDOW_DAYS)

        # Strict upper bound: do NOT include the target attempt itself in the narrative.
        code_rows = [r for r in all_code
                     if window_start <= r["_ts"] < anchor
                     and r.get("assn_id") != target_q_id]
        if len(code_rows) < 2:
            return None

        sampled = sample_code_snapshots(code_rows)

        visit_path = VISIT_LOGS_DIR / f"{user_id}.csv"
        visit_rows = []
        if visit_path.exists():
            with open(visit_path, newline="") as f:
                for row in csv.DictReader(f):
                    ts = parse_ts(row.get("timestamp"))
                    if ts is None or ts < window_start or ts >= anchor:
                        continue
                    row["_ts"] = ts
                    visit_rows.append(row)

        narrative = format_narrative(user_id, sampled, visit_rows, target_q_id)
        unique_assns = sorted({r.get("assn_id", "unknown") for r in code_rows})

        return {
            "user_id": user_id,
            "narrative": narrative,
            "narrative_char_count": len(narrative),
            "sampled_code_count": len(sampled),
            "visit_count": len(visit_rows),
            "n_unique_assns": len(unique_assns),
            "n_total_code_rows": len(code_rows),
            "n_total_code_rows_all": len(all_code),
            "anchor_ts": anchor.isoformat(),
            "anchor_kind": "target_start",
            "window_start_ts": window_start.isoformat(),
            "unique_assns": unique_assns,
            "target_q_id": target_q_id,
            "target_start_ts": target_start_iso,
            "target_active_minutes": target_minutes,
            # Generic `snapshots` field -- _target_snippet in utils/icl.py reads
            # this when khansole_snapshots is absent.
            "snapshots": target_snaps,
        }
    except Exception as e:
        return {"_error": str(e), "user_id": user_id}


# ----------------------------------------------------------- index building

def build_index(output_dir, target_q_id):
    """After per-student JSONs are on disk, compute z-score params, list
    pool-eligible uids, and emit a population-stats text blob."""
    records = []
    for f in sorted(output_dir.glob("*.json")):
        if f.stem.startswith("_"):
            continue
        with open(f) as fp:
            records.append(json.load(fp))

    n = len(records)
    if n == 0:
        print("WARNING: no records to index.")
        return

    z_params = {}
    for dim in ACTIVITY_DIMS:
        vals = [r.get(dim, 0) or 0 for r in records]
        mu = statistics.fmean(vals)
        sigma = statistics.pstdev(vals) or 1.0
        z_params[dim] = {"mean": mu, "std": sigma}

    target_uids = sorted([r["user_id"] for r in records
                          if r.get("snapshots") is not None])
    n_with_target = len(target_uids)

    target_records = [r for r in records if r.get("snapshots") is not None]
    median_active_min = (
        round(statistics.median(r["target_active_minutes"] for r in target_records), 1)
        if target_records else None
    )
    median_assns = round(statistics.median(r["n_unique_assns"] for r in records), 1)
    median_narr = round(statistics.median(r["narrative_char_count"] for r in records), 0)

    fivemin_lens = []
    for r in target_records:
        snap5 = (r.get("snapshots") or {}).get("5min")
        if snap5 and snap5.get("code"):
            fivemin_lens.append(len(snap5["code"]))
    fivemin_median_chars = (
        round(statistics.median(fivemin_lens)) if fivemin_lens else None
    )

    from collections import Counter
    assn_counts = Counter()
    for r in records:
        for a in r.get("unique_assns", []) or []:
            if a and a != target_q_id:
                assn_counts[a] += 1
    top_assns = ", ".join(f"{a} ({c})" for a, c in assn_counts.most_common(5))

    population_stats_blob = (
        f"Population stats from CIP4 (n={n} students, {n_with_target} with {target_q_id}):\n"
        f"- Median assignments completed in their last 7 days: {median_assns}\n"
        f"- Median 7-day narrative size: {median_narr:.0f} characters\n"
        + (f"- Median active minutes on {target_q_id}: {median_active_min}\n" if median_active_min else "")
        + (f"- Median {target_q_id} code length at 5-min: {fivemin_median_chars} characters\n"
           if fivemin_median_chars else "")
        + f"- Most common pre-{target_q_id} assignments: {top_assns}"
    )

    index = {
        "kind": f"cip4_{target_q_id}_pool_index",
        "target_q_id": target_q_id,
        "n_total": n,
        "n_with_target": n_with_target,
        "activity_dims": ACTIVITY_DIMS,
        "z_params": z_params,
        "target_uids": target_uids,
        # Legacy alias so utils/icl.load_pool's existing key lookup works
        # without modification (it reads "khansole_uids" historically).
        "khansole_uids": target_uids,
        "population_stats_blob": population_stats_blob,
        "built_ts": datetime.now().isoformat(timespec="seconds"),
    }

    index_path = output_dir / "_index.json"
    with open(index_path, "w") as f:
        json.dump(index, f, indent=2)
    print(f"\nIndex written: {index_path}")
    print(f"  total students:        {n}")
    print(f"  with {target_q_id}:    {n_with_target}")
    print(f"\n--- POPULATION STATS BLOB ---\n{population_stats_blob}")


# -------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True,
                    help="Target assignment id (e.g. quizzlet, stonemason).")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--index-only", action="store_true")
    args = ap.parse_args()

    output_dir = PROJECT_ROOT / "eval" / f"cip4_{args.target}_pool" / "preprocessed"
    output_dir.mkdir(parents=True, exist_ok=True)

    # dataset.json for the new pool (so brief/context resolution works
    # downstream if any scorer or method consults it).
    dataset_path = PROJECT_ROOT / "eval" / f"cip4_{args.target}_pool" / "dataset.json"
    if not dataset_path.exists():
        dataset_path.write_text(json.dumps({
            "version": 1,
            "course": "cip",
            "course_label": "Code in Place 2023 (CIP4)",
            "kind": "support",
            "target_q_id": args.target,
        }, indent=2) + "\n")
        print(f"Wrote {dataset_path}")

    if not args.index_only:
        all_files = sorted(CODE_LOGS_DIR.glob("*.csv"))
        print(f"Found {len(all_files)} CIP4 code-log CSVs in {CODE_LOGS_DIR}")
        already_done = {p.stem for p in output_dir.glob("*.json")
                        if not p.stem.startswith("_")}
        if args.force:
            already_done = set()
        remaining = [(str(f), args.target) for f in all_files
                     if f.stem not in already_done]
        print(f"Already preprocessed: {len(already_done)}; to process: {len(remaining)}")

        n_saved, n_skipped, n_errors = 0, 0, 0
        with multiprocessing.Pool(args.workers) as pool:
            for result in tqdm(pool.imap_unordered(process_student_arg, remaining),
                               total=len(remaining),
                               desc=f"CIP4 {args.target}"):
                if result is None:
                    n_skipped += 1
                    continue
                if "_error" in result:
                    n_errors += 1
                    print(f"  Error ({result['user_id']}): {result['_error']}", file=sys.stderr)
                    continue
                with open(output_dir / f"{result['user_id']}.json", "w") as f:
                    json.dump(result, f, indent=2)
                n_saved += 1
        print(f"\nDone: saved {n_saved}, skipped {n_skipped}, errors {n_errors}")

    build_index(output_dir, args.target)


if __name__ == "__main__":
    main()
