"""
_raw_logs.py -- per-bucket fetcher: all code snapshots within a time window.

The bucketed snapshots in preprocessed/ keep only one row per 5/10/15-min
target. future_narrative needs every intermediate snapshot in the first
N minutes, so this module re-reads the raw source data.

Public API:
    load_window_snapshots(student, minutes)
        Dispatches on student["_bucket"]. Returns a list of dicts:
            {"ts": iso-string, "seconds_from_start": float, "code": str}
        sorted ascending by ts, with consecutive duplicates (same code
        text in a row) collapsed to one.

Dispatch:
    cip5_khansole       -> data/code_logs/cip5/<uid>.csv, assn_id=khansole
    cs109_<qtr>_<q_id>  -> data/cs109/<qtr>/timings/<uid>.json,
                           psets[target_pset][target_q_id].timings
"""

import csv
import json
import sys
import threading
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

csv.field_size_limit(sys.maxsize)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# FalconCode is one shared per-course runs CSV + one big shared hash->source
# CSV. Per-student lookups would re-scan those huge files; instead we lazy-
# load them once per course / hash-set and cache the result, guarded by a
# lock so multi-threaded callers (compute_future workers) don't double-scan.
_FALCON_TERM_TO_COURSE_ID = {"sp21": "2", "fa21": "3", "sp22": "4"}
_FALCON_RUNS_CACHE = {}    # course_id -> {student_id: [(ts, problem_id, code_hash), ...]}
_FALCON_HASH_CACHE = {}    # code_hash -> source_code
_FALCON_RUNS_LOCK = threading.Lock()
_FALCON_HASH_LOCK = threading.Lock()


def _parse_ts(s):
    if not s:
        return None
    s = s.strip()
    try:
        if s.endswith("Z"):
            return datetime.fromisoformat(s[:-1]).replace(tzinfo=timezone.utc)
        return datetime.fromisoformat(s).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _dedupe_consecutive(snaps):
    # Raw logs often have many entries with identical code in a row
    # (the editor fires on focus / blur even with no edits). Collapse to
    # one per distinct code-state run.
    out = []
    last_code = None
    for s in snaps:
        if s["code"] == last_code:
            continue
        out.append(s)
        last_code = s["code"]
    return out


def _load_cip5(student, minutes, q_id):
    # All cip5 assignments share one csv per student (rows keyed by assn_id).
    # khansole / quizzlet / stonemason differ only in the assn_id filter and
    # the preprocessed-record key for the start timestamp (<q_id>_start_ts).
    uid = student["user_id"]
    start_key = f"{q_id}_start_ts"
    start_ts = _parse_ts(student.get(start_key))
    if not start_ts:
        raise ValueError(f"student {uid}: missing {start_key}")
    end_ts = start_ts + timedelta(minutes=minutes)

    csv_path = PROJECT_ROOT / "data" / "code_logs" / "cip5" / f"{uid}.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"raw CIP5 log missing: {csv_path}")

    rows = []
    with open(csv_path, newline="") as f:
        for r in csv.DictReader(f):
            if r.get("assn_id") != q_id:
                continue
            ts = _parse_ts(r.get("lastUpdated") or r.get("lastEdit"))
            if ts is None:
                continue
            if not (start_ts <= ts <= end_ts):
                continue
            rows.append({
                "ts": ts.isoformat(),
                "seconds_from_start": round((ts - start_ts).total_seconds(), 1),
                "code": r.get("code", ""),
            })
    rows.sort(key=lambda x: x["ts"])
    return _dedupe_consecutive(rows)


def _load_cs109(student, minutes):
    uid = student["user_id"]
    quarter = student.get("target_quarter")
    pset = student.get("target_pset")
    q_id = student.get("target_q_id")
    if not (quarter and pset and q_id):
        raise ValueError(
            f"student {uid}: missing target_quarter/target_pset/target_q_id"
        )

    first_edit_ts = _parse_ts(student.get("target_first_edit_ts"))
    if not first_edit_ts:
        raise ValueError(f"student {uid}: missing target_first_edit_ts")
    end_ts = first_edit_ts + timedelta(minutes=minutes)

    timings_path = PROJECT_ROOT / "data" / "cs109" / quarter / "timings" / f"{uid}.json"
    if not timings_path.exists():
        raise FileNotFoundError(f"raw CS109 timings missing: {timings_path}")

    with open(timings_path) as f:
        data = json.load(f)
    timings = (((data.get("psets") or {}).get(pset) or {}).get(q_id) or {}).get("timings") or []

    rows = []
    for t in timings:
        ts = _parse_ts(t.get("time_stamp"))
        if ts is None:
            continue
        if not (first_edit_ts <= ts <= end_ts):
            continue
        # CS109 code-typed Qs store editor source in `explanation`; numeric-typed
        # Qs (whats_random, mutation_clock) store the answer in `content`. The
        # `reconstruct_snapshot` helper in handle_data/cs109/build_eval.py uses
        # the same fallback rule, so we mirror it here for consistency.
        code = t.get("explanation")
        if not (isinstance(code, str) and code.strip()):
            code = t.get("content")
        if not isinstance(code, str):
            continue
        rows.append({
            "ts": ts.isoformat(),
            "seconds_from_start": round((ts - first_edit_ts).total_seconds(), 1),
            "code": code,
        })
    rows.sort(key=lambda x: x["ts"])
    return _dedupe_consecutive(rows)


def _falconcode_runs_for_course(course_id):
    """Lazy-load all runs for a FalconCode course, indexed by student_id."""
    if course_id in _FALCON_RUNS_CACHE:
        return _FALCON_RUNS_CACHE[course_id]
    with _FALCON_RUNS_LOCK:
        if course_id in _FALCON_RUNS_CACHE:
            return _FALCON_RUNS_CACHE[course_id]
        path = PROJECT_ROOT / "data" / "falconcode" / "falconcode_v1_table_runs.csv"
        d = defaultdict(list)
        with open(path) as f:
            for row in csv.DictReader(f):
                if row["course_id"] != course_id:
                    continue
                ts = _parse_ts(row["timestamp"])
                if ts is None:
                    continue
                d[row["student_id"]].append((ts, row["problem_id"], row["code_hash"]))
        for s in d:
            d[s].sort(key=lambda r: r[0])
        _FALCON_RUNS_CACHE[course_id] = dict(d)
        return _FALCON_RUNS_CACHE[course_id]


def _falconcode_hash_to_source(needed_hashes):
    """Return {hash: source_code} for each needed hash, scanning code_samples
    once for anything not yet cached."""
    needed = set(needed_hashes)
    with _FALCON_HASH_LOCK:
        missing = needed - set(_FALCON_HASH_CACHE)
        if missing:
            path = PROJECT_ROOT / "data" / "falconcode" / "falconcode_v1_code_samples.csv"
            remaining = set(missing)
            with open(path) as f:
                for row in csv.DictReader(f):
                    h = row["hash"]
                    if h in remaining:
                        _FALCON_HASH_CACHE[h] = row["source_code"]
                        remaining.discard(h)
                        if not remaining:
                            break
        return {h: _FALCON_HASH_CACHE.get(h, "") for h in needed}


def _load_falconcode(student, minutes):
    # FalconCode submission events: one row in runs.csv per click of "Run".
    # We pull every target-problem submission in the first `minutes` after
    # the student's first edit on the target, dereference each row's
    # code_hash via code_samples.csv, and apply the same template-header
    # strip that handle_data/falconcode/preprocess.py applies to the
    # preprocessed snapshots.
    from handle_data.falconcode.preprocess import strip_template_header

    uid = student["user_id"]
    target_quarter = student.get("target_quarter")
    target_q_id = student.get("target_q_id")
    if not (target_quarter and target_q_id):
        raise ValueError(f"student {uid}: missing target_quarter / target_q_id")
    first_edit_ts = _parse_ts(student.get("target_first_edit_ts"))
    if not first_edit_ts:
        raise ValueError(f"student {uid}: missing target_first_edit_ts")
    end_ts = first_edit_ts + timedelta(minutes=minutes)

    course_id = _FALCON_TERM_TO_COURSE_ID.get(target_quarter)
    if not course_id:
        raise ValueError(
            f"student {uid}: unknown FalconCode quarter {target_quarter!r}"
        )

    runs = _falconcode_runs_for_course(course_id).get(uid, [])
    in_window = [
        (ts, h) for ts, pid, h in runs
        if pid == target_q_id and first_edit_ts <= ts <= end_ts
    ]
    if not in_window:
        return []

    hash_to_src = _falconcode_hash_to_source({h for _, h in in_window})

    rows = [
        {
            "ts": ts.isoformat(),
            "seconds_from_start": round((ts - first_edit_ts).total_seconds(), 1),
            "code": strip_template_header(hash_to_src.get(h, "")),
        }
        for ts, h in in_window
    ]
    rows.sort(key=lambda x: x["ts"])
    return _dedupe_consecutive(rows)


def load_window_snapshots(student, minutes):
    """
    Return all in-window code snapshots for `student`, dispatching on bucket.

    Returns: list of {ts, seconds_from_start, code} dicts, sorted ascending,
    with consecutive duplicate code states collapsed.
    """
    bucket = student.get("_bucket")
    if not bucket:
        raise ValueError(
            f"student {student.get('user_id')} missing _bucket; cannot dispatch"
        )
    if bucket.startswith("cip5_"):
        return _load_cip5(student, minutes, q_id=bucket[len("cip5_"):])
    if bucket.startswith("cs109_"):
        return _load_cs109(student, minutes)
    if bucket.startswith("falconcode_"):
        return _load_falconcode(student, minutes)
    raise NotImplementedError(
        f"raw-log loader not implemented for bucket {bucket!r}. "
        f"Add a dispatch branch in futures/_raw_logs.py."
    )
