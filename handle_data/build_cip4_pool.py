"""
build_cip4_pool.py -- Build the CIP4 retrieval pool for ICL methods.

For each CIP4 student that has a code-log CSV in data/code_logs/cip4/:
  1. If the student has khansole activity, anchor on their khansole start
     and window the narrative to the 7 days STRICTLY BEFORE that point.
     This (a) matches the CIP5 query distribution (CIP5 narratives are
     also "7 days before khansole start"), and (b) prevents the student's
     own khansole code from leaking into the retrieval-side narrative.
     For students without khansole, fall back to anchoring on their last
     code event (those students are not in the retrieval pool anyway).
  2. Sample one code snapshot per minute per assn_id.
  3. Add visit-log rows in the same window.
  4. Build a text narrative the same shape as eval/preprocessed/<set>/<uid>.json.
  5. If the student has any khansole rows: extract khansole snapshots at
     5 / 10 / 15 minutes from THEIR khansole start. These are the
     "outcomes" used by ICL methods.
  6. Record raw activity counts for similarity matching.

Then writes a single _index.json containing:
  - z-score normalization params (mean, std) over the activity vectors,
    so methods can find nearest neighbors without recomputing each time.
  - the list of uids that have khansole snapshots (the actual
    retrievable pool — students without khansole have no useful outcome).
  - a small population_stats text blob ready to drop into a prompt.

Output:
    eval/preprocessed/cip4_pool/<uid>.json
        {user_id, narrative, narrative_char_count, sampled_code_count,
         visit_count, n_unique_assns, n_total_code_rows, ...,
         khansole_snapshots: {"5min"|"10min"|"15min": {code, ts}|None} | None,
         khansole_start_ts, khansole_active_minutes}
    eval/preprocessed/cip4_pool/_index.json
        {z_params, khansole_uids, population_stats_blob, n_with_khansole, ...}

Idempotent: re-run after more CIP4 logs land. --force re-does everyone.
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
OUTPUT_DIR    = PROJECT_ROOT / "eval" / "preprocessed" / "cip4_pool"

SNAPSHOT_INTERVAL_SECONDS = 60
WINDOW_DAYS = 7

# Khansole snapshot extraction (matches handle_data/build_large_eval.py for CIP5).
KHANSOLE_TARGETS_MIN = [5, 10, 15]
IDLE_GAP_MINUTES = 5
MIN_KHANSOLE_ACTIVE_MIN = 2  # weaker than CIP5's 5 -- we just want SOME signal

# Activity-vector dimensions used for similarity. Order matters; the
# z-score params in _index.json use this same order.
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
    """One snapshot per minute per assn_id."""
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


def format_narrative(user_id, sampled_code, visit_entries, anchor_kind="last_code"):
    events = []
    for e in sampled_code:
        events.append({"ts": e["_ts"].isoformat(), "kind": "code",
                       "assn": e.get("assn_id", "unknown"),
                       "code": e.get("code", "")})
    for v in visit_entries:
        events.append({"ts": v["_ts"].isoformat(), "kind": "visit",
                       "path": v.get("path", "")})
    events.sort(key=lambda x: x["ts"])

    period_str = ("7 days before this student attempted khansole"
                  if anchor_kind == "khansole_start"
                  else "7 days before their last CIP4 code event")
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


def extract_khansole(all_code):
    """
    Find khansole rows (sorted), pick snapshots at 5/10/15 min from
    their first khansole edit, and compute simple active-minute count.
    Returns (snapshots_dict, start_ts, active_minutes) or (None, None, None)
    if no usable khansole activity.
    """
    khans = [r for r in all_code if r.get("assn_id") == "khansole"]
    if len(khans) < 2:
        return None, None, None
    khans.sort(key=lambda r: r["_ts"])
    start_ts = khans[0]["_ts"]

    # Active-minute estimate (same logic as build_large_eval).
    gap_limit_sec = IDLE_GAP_MINUTES * 60
    active_seconds = 0.0
    for i in range(len(khans) - 1):
        gap = (khans[i + 1]["_ts"] - khans[i]["_ts"]).total_seconds()
        if gap > gap_limit_sec:
            continue
        if khans[i + 1].get("code", "") != khans[i].get("code", ""):
            active_seconds += gap
    active_minutes = active_seconds / 60
    if active_minutes < MIN_KHANSOLE_ACTIVE_MIN:
        # Too little activity to be a useful "outcome" exemplar.
        return None, None, None

    # Pick snapshot per target minute: the row with offset closest to the target.
    snapshots = {}
    for tmin in KHANSOLE_TARGETS_MIN:
        target_sec = tmin * 60
        best, best_diff = None, None
        for r in khans:
            offset = (r["_ts"] - start_ts).total_seconds()
            diff = abs(offset - target_sec)
            # Reasonable bucket: within tmin minutes of the target.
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

def process_student(csv_path_str):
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

        # Compute khansole markers up front so we can anchor on them.
        khan_snaps, khan_start_iso, khan_minutes = extract_khansole(all_code)

        # Anchor: khansole start when present (matches CIP5 query
        # distribution + prevents khansole leakage); otherwise last code.
        if khan_start_iso is not None:
            anchor = parse_ts(khan_start_iso)
            anchor_kind = "khansole_start"
        else:
            anchor = all_code[-1]["_ts"]
            anchor_kind = "last_code"

        window_start = anchor - timedelta(days=WINDOW_DAYS)

        # Strict upper bound when khansole-anchored: do NOT include any
        # code from the khansole attempt itself in the narrative.
        if anchor_kind == "khansole_start":
            code_rows = [r for r in all_code
                         if window_start <= r["_ts"] < anchor
                         and r.get("assn_id") != "khansole"]
            visit_upper_excl = anchor
        else:
            code_rows = [r for r in all_code if r["_ts"] >= window_start]
            visit_upper_excl = None  # legacy: include up to anchor inclusive

        if len(code_rows) < 2:
            return None

        sampled = sample_code_snapshots(code_rows)

        visit_path = VISIT_LOGS_DIR / f"{user_id}.csv"
        visit_rows = []
        if visit_path.exists():
            with open(visit_path, newline="") as f:
                for row in csv.DictReader(f):
                    ts = parse_ts(row.get("timestamp"))
                    if ts is None or ts < window_start:
                        continue
                    if visit_upper_excl is not None:
                        if ts >= visit_upper_excl:
                            continue
                    else:
                        if ts > anchor:
                            continue
                    row["_ts"] = ts
                    visit_rows.append(row)

        narrative = format_narrative(user_id, sampled, visit_rows,
                                      anchor_kind=anchor_kind)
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
            "anchor_kind": anchor_kind,
            "window_start_ts": window_start.isoformat(),
            "unique_assns": unique_assns,
            "khansole_snapshots": khan_snaps,
            "khansole_start_ts": khan_start_iso,
            "khansole_active_minutes": khan_minutes,
            "snapshots": None,
        }
    except Exception as e:
        return {"_error": str(e), "user_id": user_id}


# ----------------------------------------------------------- index building

def build_index():
    """
    After per-student JSONs are on disk, compute z-score params over the
    activity vectors, list khansole-eligible uids, and produce a small
    population-stats text blob ready to inject into a prompt.
    """
    records = []
    for f in sorted(OUTPUT_DIR.glob("*.json")):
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

    khansole_uids = sorted([r["user_id"] for r in records
                            if r.get("khansole_snapshots") is not None])
    n_with_khansole = len(khansole_uids)

    # ---- population stats blob (text-only, no LLM needed) ----------------
    # These are aggregate facts about the CIP4 pool that we drop straight
    # into a prompt. Edit the lines to taste; the file is regenerated on
    # every build_cip4_pool run.
    khan_records = [r for r in records if r.get("khansole_snapshots") is not None]
    median_active_min = (
        round(statistics.median(r["khansole_active_minutes"] for r in khan_records), 1)
        if khan_records else None
    )
    median_assns = round(statistics.median(r["n_unique_assns"] for r in records), 1)
    median_narr = round(statistics.median(r["narrative_char_count"] for r in records), 0)

    # 5-min snapshot length distribution (proxy for "how far did they get")
    fivemin_lens = []
    for r in khan_records:
        snap5 = (r.get("khansole_snapshots") or {}).get("5min")
        if snap5 and snap5.get("code"):
            fivemin_lens.append(len(snap5["code"]))
    fivemin_median_chars = (
        round(statistics.median(fivemin_lens)) if fivemin_lens else None
    )

    # Most common pre-khansole assignments (what students worked on before).
    from collections import Counter
    assn_counts = Counter()
    for r in records:
        for a in r.get("unique_assns", []) or []:
            if a and a != "khansole":
                assn_counts[a] += 1
    top_assns = ", ".join(f"{a} ({c})" for a, c in assn_counts.most_common(5))

    population_stats_blob = (
        f"Population stats from CIP4 (n={n} students, {n_with_khansole} with khansole):\n"
        f"- Median assignments completed in their last 7 days: {median_assns}\n"
        f"- Median 7-day narrative size: {median_narr:.0f} characters\n"
        + (f"- Median active minutes on khansole: {median_active_min}\n" if median_active_min else "")
        + (f"- Median khansole code length at 5-min: {fivemin_median_chars} characters\n"
           if fivemin_median_chars else "")
        + f"- Most common pre-khansole assignments: {top_assns}"
    )

    index = {
        "kind": "cip4_pool_index",
        "n_total": n,
        "n_with_khansole": n_with_khansole,
        "activity_dims": ACTIVITY_DIMS,
        "z_params": z_params,
        "khansole_uids": khansole_uids,
        "population_stats_blob": population_stats_blob,
        "built_ts": datetime.now().isoformat(timespec="seconds"),
    }

    with open(OUTPUT_DIR / "_index.json", "w") as f:
        json.dump(index, f, indent=2)
    print(f"\nIndex written: {OUTPUT_DIR / '_index.json'}")
    print(f"  total students:        {n}")
    print(f"  with khansole:         {n_with_khansole}")
    print(f"  activity-vec z-params: {list(z_params.keys())}")
    print(f"\n--- POPULATION STATS BLOB ---\n{population_stats_blob}")


# -------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--index-only", action="store_true",
                    help="skip per-student work; just rebuild _index.json from "
                         "what's already on disk")
    args = ap.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if not args.index_only:
        all_files = sorted(CODE_LOGS_DIR.glob("*.csv"))
        print(f"Found {len(all_files)} CIP4 code-log CSVs in {CODE_LOGS_DIR}")
        already_done = {p.stem for p in OUTPUT_DIR.glob("*.json")
                        if not p.stem.startswith("_")}
        if args.force:
            already_done = set()
        remaining = [str(f) for f in all_files if f.stem not in already_done]
        print(f"Already preprocessed: {len(already_done)}; to process: {len(remaining)}")

        n_saved, n_skipped, n_errors = 0, 0, 0
        with multiprocessing.Pool(args.workers) as pool:
            for result in tqdm(pool.imap_unordered(process_student, remaining),
                               total=len(remaining), desc="CIP4 students"):
                if result is None:
                    n_skipped += 1
                    continue
                if "_error" in result:
                    n_errors += 1
                    print(f"  Error ({result['user_id']}): {result['_error']}", file=sys.stderr)
                    continue
                with open(OUTPUT_DIR / f"{result['user_id']}.json", "w") as f:
                    json.dump(result, f, indent=2)
                n_saved += 1
        print(f"\nDone: saved {n_saved}, skipped {n_skipped}, errors {n_errors}")

    build_index()


if __name__ == "__main__":
    main()
