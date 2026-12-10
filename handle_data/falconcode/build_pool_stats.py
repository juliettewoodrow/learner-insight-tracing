"""
handle_data/falconcode/build_pool_stats.py

Fill the z_params + population_stats_blob fields on a FalconCode sp21 support
pool's preprocessed/_index.json. The minimal index that build_pool.py wrote
left both as None pending the FalconCode-ICL wire-up; this script computes
them so icl_similar_with_pop / icl_population_only have something to read.

Simpler than the CS109 equivalent: FalconCode has no pset concept (problems
are flat per-course), and fa21 / sp21 share the same problem IDs verbatim,
so there are no "moved between psets" / "removed from curriculum" cases to
classify -- the cross-quarter notes just check for fa21-only or sp21-only
problem IDs in the pre-target window.

Pre-target problem IDs are extracted from narratives via the regex
"Submission on <problem_id> [type]" (the format render_narrative emits).

Usage:
    python handle_data/falconcode/build_pool_stats.py \\
        --bucket falconcode_sp21_pool_lsn20_popularnames
    python handle_data/falconcode/build_pool_stats.py \\
        --bucket falconcode_sp21_pool_lsn24_education \\
        --eval-bucket falconcode_fa21_education
    python handle_data/falconcode/build_pool_stats.py --all
"""

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from utils import datasets as ds

EVAL_ROOT = PROJECT_ROOT / "eval"

# FalconCode narrative format: "[hh:mm:ss] Submission on <problem_id> [<type>] score=..."
QID_PATTERN = re.compile(r"Submission on\s+([^\s/]+)\s*\[")

# Pool/eval bucket name -> target_q_id. We expect:
#   falconcode_fa21_<short>          eval bucket
#   falconcode_sp21_pool_<problem>   support pool
EVAL_BUCKET_FROM_POOL = {
    "falconcode_sp21_pool_lsn20_popularnames":  "falconcode_fa21_popularnames",
    "falconcode_sp21_pool_lsn24_education":     "falconcode_fa21_education",
    "falconcode_sp21_pool_lsn15_titanicfares":  "falconcode_fa21_titanicfares",
}


def extract_pre_target_qids(narrative, target_q_id):
    """Return a set of problem_ids seen in `narrative`, excluding the target."""
    seen = set()
    for q_id in QID_PATTERN.findall(narrative or ""):
        if q_id == target_q_id:
            continue
        seen.add(q_id)
    return seen


def collect_qids_from_bucket(bucket, target_q_id):
    """Walk every preprocessed record in `bucket`. Return:
        qid_count: problem_id -> number of students who saw it (any pset)."""
    preproc = ds.preprocessed_dir(bucket)
    qid_count = Counter()
    for fp in sorted(preproc.glob("*.json")):
        if fp.name.startswith("_"):
            continue
        with open(fp) as f:
            r = json.load(f)
        for q_id in extract_pre_target_qids(r.get("narrative", ""), target_q_id):
            qid_count[q_id] += 1
    return qid_count


def compute(bucket, eval_bucket=None):
    cfg = ds.load_config(bucket) or {}
    target_q_id = cfg.get("target_q_id")
    cohort_label = cfg.get("cohort_label") or cfg.get("course_label") or bucket
    semantic_notes = cfg.get("semantic_notes") or []
    if not target_q_id:
        raise RuntimeError(f"{bucket}/dataset.json has no target_q_id")

    preproc = ds.preprocessed_dir(bucket)
    index_path = preproc / "_index.json"
    if not index_path.exists():
        raise FileNotFoundError(f"{index_path} not found; run build_pool.py first")
    with open(index_path) as f:
        index = json.load(f)

    activity_dims = index.get("activity_dims") or [
        "narrative_char_count", "sampled_code_count", "n_unique_questions",
    ]

    records = []
    for fp in sorted(preproc.glob("*.json")):
        if fp.name.startswith("_"):
            continue
        with open(fp) as f:
            records.append(json.load(f))
    if not records:
        raise RuntimeError(f"No preprocessed records in {preproc}")

    # ---- z-params over the declared activity_dims ---------------------------
    z_params = {}
    for dim in activity_dims:
        vals = [float(r.get(dim, 0) or 0) for r in records]
        mu = statistics.fmean(vals)
        sigma = statistics.pstdev(vals) or 1.0
        z_params[dim] = {"mean": mu, "std": sigma}

    # ---- target snapshot stats ---------------------------------------------
    target_records = []
    for r in records:
        snaps = r.get("snapshots") or {}
        if any(snaps.get(k) for k in ("5min", "10min", "15min")):
            target_records.append(r)

    elapsed_min_vals = [r.get("target_elapsed_minutes") for r in target_records
                        if r.get("target_elapsed_minutes") is not None]
    median_elapsed_min = (round(statistics.median(elapsed_min_vals), 1)
                          if elapsed_min_vals else None)

    fivemin_lens = []
    for r in target_records:
        snap5 = (r.get("snapshots") or {}).get("5min")
        if snap5 and snap5.get("code"):
            fivemin_lens.append(len(snap5["code"]))
    fivemin_median_chars = round(statistics.median(fivemin_lens)) if fivemin_lens else None

    median_questions = round(statistics.median(
        r.get("n_unique_questions", 0) for r in records), 1)
    median_narr = round(statistics.median(
        r.get("narrative_char_count", 0) for r in records), 0)
    median_submissions = round(statistics.median(
        r.get("sampled_code_count", 0) for r in records), 1)

    # ---- pre-target problem_ids in the support cohort -----------------------
    sp21_qid_count = collect_qids_from_bucket(bucket, target_q_id)
    top_qids = ", ".join(
        f"{q} ({sp21_qid_count[q]})"
        for q, _ in sorted(sp21_qid_count.items(), key=lambda kv: -kv[1])[:8]
    )

    # ---- assemble the blob -------------------------------------------------
    n_total = len(records)
    n_with_target = len(target_records)
    blob_lines = [
        f"Population stats from {cohort_label} (n={n_total} students, "
        f"{n_with_target} with {target_q_id}):",
        f"- Median distinct problems touched in their last 7 days: {median_questions}",
        f"- Median submissions in their last 7 days: {median_submissions}",
        f"- Median 7-day narrative size: {median_narr:.0f} characters",
    ]
    if median_elapsed_min is not None:
        blob_lines.append(
            f"- Median elapsed minutes from first to last submission on "
            f"{target_q_id}: {median_elapsed_min}")
    if fivemin_median_chars is not None:
        blob_lines.append(
            f"- Median {target_q_id} code length at 5-min: "
            f"{fivemin_median_chars} characters")
    if top_qids:
        blob_lines.append(
            f"- Most common pre-{target_q_id} problems (sp21): {top_qids}")

    # ---- cross-cohort sp21 vs fa21 notes (FalconCode has flat problems,
    #      so this is just set-diff on which problem_ids appear at all). -----
    if eval_bucket:
        fa21_qid_count = collect_qids_from_bucket(eval_bucket, target_q_id)
        sp21_pre = set(sp21_qid_count.keys())
        fa21_pre = set(fa21_qid_count.keys())
        only_sp21 = sorted(sp21_pre - fa21_pre)
        only_fa21 = sorted(fa21_pre - sp21_pre)
        diff_lines = []
        if only_sp21:
            shown = only_sp21[:10]
            tail = f" (+ {len(only_sp21) - 10} more)" if len(only_sp21) > 10 else ""
            diff_lines.append(
                f"- Problems sp21 students did before {target_q_id} that fa21 "
                f"students didn't: {', '.join(shown)}{tail}"
            )
        if only_fa21:
            shown = only_fa21[:10]
            tail = f" (+ {len(only_fa21) - 10} more)" if len(only_fa21) > 10 else ""
            diff_lines.append(
                f"- Problems fa21 students did before {target_q_id} that sp21 "
                f"students didn't: {', '.join(shown)}{tail}"
            )
        if diff_lines:
            blob_lines.append("")
            blob_lines.append("Cross-cohort syllabus differences (sp21 -> fa21):")
            blob_lines.extend(diff_lines)

    # ---- semantic notes from dataset.json ----------------------------------
    if semantic_notes:
        blob_lines.append("")
        blob_lines.append("Curriculum content notes (manually curated):")
        for note in semantic_notes:
            blob_lines.append(f"- {note}")

    population_stats_blob = "\n".join(blob_lines)

    # ---- update the index file ---------------------------------------------
    index["z_params"] = z_params
    index["population_stats_blob"] = population_stats_blob
    index["stats_built_ts"] = datetime.now(timezone.utc).isoformat()

    tmp = index_path.with_suffix(".json.tmp")
    with open(tmp, "w") as f:
        json.dump(index, f, indent=2)
    tmp.replace(index_path)

    print(f"Updated {index_path}")
    print(f"  z_params dims:  {list(z_params.keys())}")
    print(f"  n_total: {n_total}  n_with_target: {n_with_target}")
    print()
    print("--- POPULATION STATS BLOB ---")
    print(population_stats_blob)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", action="append", default=[],
                    help="Pool bucket name; pass multiple times.")
    ap.add_argument("--all", action="store_true",
                    help="Process every falconcode_*_pool_* under eval/.")
    ap.add_argument("--eval-bucket", default=None,
                    help="Paired eval bucket for cross-cohort diff (default: auto).")
    args = ap.parse_args()

    pools = list(args.bucket)
    if args.all:
        for p in sorted(EVAL_ROOT.glob("falconcode_*_pool_*")):
            if p.is_dir():
                pools.append(p.name)
    if not pools:
        ap.error("Pass at least one --bucket or use --all.")

    for pool in pools:
        eval_bucket = args.eval_bucket or EVAL_BUCKET_FROM_POOL.get(pool)
        compute(pool, eval_bucket)
        print()


if __name__ == "__main__":
    main()
