"""
handle_data/falconcode/preprocess.py -- compress FalconCode raw logs into narrative + snapshots.

For each student in eval/<bucket>/sets/<uid>.json (built by build_eval.py),
walk the student's full run history in falconcode runs.csv, pull the 7-day
window strictly before target_first_edit_ts (cross-problem), and emit a
chronological narrative of all submissions in that window. Each submission
contributes its problem_id, type, score, and full source_code.

Output: eval/<bucket>/preprocessed/<uid>.json

Idempotent. Re-runs skip students already on disk unless --force.

Because runs.csv is 200 MB and code_samples.csv is 2.5 GB, this script
indexes both ONCE for the requested term, then builds narratives in a single
pass over the affected students. It does not parallelize across processes
(the in-memory dictionaries are already the dominant cost).

Usage:
    python handle_data/falconcode/preprocess.py --eval-set falconcode_fa21_popularnames
    python handle_data/falconcode/preprocess.py --eval-set falconcode_fa21_popularnames --force --limit 5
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

LOOKBACK_DAYS = 7
MAX_NARRATIVE_CHARS = 900_000   # leave headroom under gemini context cap

TERM_TO_COURSE_ID = {"sp21": "2", "fa21": "3", "sp22": "4"}


def parse_ts(s):
    return datetime.fromisoformat(s)


def load_runs_for_course(course_id):
    runs_path = FALCON_DATA_ROOT / "falconcode_v1_table_runs.csv"
    by_student = defaultdict(list)
    with open(runs_path) as f:
        for row in csv.DictReader(f):
            if row["course_id"] != course_id:
                continue
            by_student[row["student_id"]].append({
                "ts": parse_ts(row["timestamp"]),
                "problem_id": row["problem_id"],
                "code_hash": row["code_hash"],
                "score": row["score"],
            })
    for s in by_student:
        by_student[s].sort(key=lambda r: r["ts"])
    return by_student


def load_problem_meta():
    """Return {problem_id: type} ; we don't qualify by course since
    FalconCode reuses some problem ids across terms but we only care about
    the bucket's term anyway (loaded course-restricted upstream)."""
    p_path = FALCON_DATA_ROOT / "falconcode_v1_table_problems.csv"
    meta = {}
    with open(p_path) as f:
        for row in csv.DictReader(f):
            # Last write wins if duplicate across terms — fine since we
            # only look up problems the student actually ran in this term.
            meta[(row["course_id"], row["id"])] = row["type"]
    return meta


def collect_window_runs(student_runs, target_q_id, target_first_edit_ts):
    """Strict 7-day pre-target window, cross-problem. Excludes any run on the
    target problem itself (those are 'in-progress' samples, not history)."""
    win_start = target_first_edit_ts - timedelta(days=LOOKBACK_DAYS)
    return [r for r in student_runs
            if r["problem_id"] != target_q_id
            and win_start <= r["ts"] < target_first_edit_ts]


import re

# Patterns for FalconCode template-header stripping. Every CS110 starter file
# begins with a # AUTOGRADER IMPORT REMOVED line (inserted by the dataset
# release pipeline) plus a banner of `# Lab:` / `# Course:` / `# Problem
# Statement:` lines copied verbatim from the assignment template. Across a
# 7-day window of 80-150 submissions this boilerplate dominates the narrative
# (~40-60% of all code-block characters), so we strip the contiguous comment
# header at the TOP of each submission. We only strip leading comment lines
# until we hit the first non-`#`, non-blank line. Inline comments later in the
# file are untouched.
_HEADER_PREFIXES = (
    "lab:", "course:", "lesson:", "project:", "pex",
    "problem statement", "note", "notes",
    "assignment", "objective",
)
_DASH_LINE_RE = re.compile(r"^[-=*#\s]{3,}$")


def strip_template_header(src):
    """Drop the leading banner-comment block at the top of a FalconCode
    submission. See module docstring for rationale.

    Stops as soon as a non-comment, non-blank line appears (the first line of
    actual student code). Returns the source unchanged if nothing matches."""
    if not src:
        return src
    lines = src.split("\n")
    i = 0
    in_problem_block = False
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if stripped == "":
            i += 1
            continue
        if not stripped.startswith("#"):
            break
        rest = stripped.lstrip("#").strip().lower()
        is_autograder = (stripped == "# AUTOGRADER IMPORT REMOVED")
        is_dash       = bool(_DASH_LINE_RE.match(stripped))
        is_banner     = any(rest.startswith(p) for p in _HEADER_PREFIXES)
        if is_autograder or is_dash or is_banner:
            if rest.startswith("problem statement"):
                in_problem_block = True
            i += 1
            continue
        if in_problem_block:
            # continuation of the Problem-Statement comment block
            i += 1
            continue
        break
    return "\n".join(lines[i:])


def render_narrative(uid, target_q_id, target_quarter, target_first_edit_ts,
                     window_runs, hash_to_src, problem_type):
    """Format window submissions into a chronological narrative grouped by date.
    Each submission appears with timestamp, problem, type, score, and full
    source code (with the template-header banner stripped via
    strip_template_header). Returns (narrative_str, truncated_bool, kept_count)."""
    lines = []
    lines.append(f"=== Activity log for student {uid} (FalconCode {target_quarter}) ===")
    lines.append(f"Period: {LOOKBACK_DAYS} days before starting {target_q_id}")
    lines.append(f"{target_q_id} first submission: {target_first_edit_ts.isoformat()}")
    lines.append("")

    current_date = None
    truncated = False
    kept = 0
    char_budget = MAX_NARRATIVE_CHARS

    for r in window_runs:
        ts_iso = r["ts"].isoformat()
        date_str = ts_iso[:10]
        time_str = ts_iso[11:19]
        if date_str != current_date:
            current_date = date_str
            lines.append(f"--- {date_str} ---")
            lines.append("")

        ptype = problem_type.get(r["problem_id"], "?")
        score = r.get("score", "")
        raw_src = hash_to_src.get(r["code_hash"], "")
        src = strip_template_header(raw_src)
        chunk = [
            f"[{time_str}] Submission on {r['problem_id']} [{ptype}] score={score}",
            "```python",
            src,
            "```",
            "",
        ]
        chunk_text = "\n".join(chunk)

        if char_budget - len(chunk_text) < 0:
            truncated = True
            lines.append(f"[narrative truncated at {MAX_NARRATIVE_CHARS} chars; "
                         f"{len(window_runs) - kept} more submissions omitted]")
            break
        lines.append(chunk_text)
        char_budget -= len(chunk_text) + 1
        kept += 1

    return "\n".join(lines), truncated, kept


def preprocess_one(set_path, by_student, hash_to_src, problem_type, force):
    bucket = set_path.parents[1].name
    out_dir = set_path.parents[1] / "preprocessed"
    out_path = out_dir / set_path.name
    if out_path.exists() and not force:
        return ("skipped", set_path.stem)

    rec = json.load(open(set_path))
    uid = rec["user_id"]
    target_q_id = rec["target_q_id"]
    target_quarter = rec["target_quarter"]
    target_first_edit = parse_ts(rec["target_first_edit_ts"])

    student_runs = by_student.get(uid)
    if student_runs is None:
        return ("missing_runs", uid)

    window_runs = collect_window_runs(student_runs, target_q_id, target_first_edit)
    n_unique_problems = len({r["problem_id"] for r in window_runs})

    # Course id is needed for problem_type lookups
    course_id = TERM_TO_COURSE_ID[target_quarter]
    p_type_term = {pid: t for (cid, pid), t in problem_type.items() if cid == course_id}

    narrative, truncated, kept = render_narrative(
        uid, target_q_id, target_quarter, target_first_edit,
        window_runs, hash_to_src, p_type_term,
    )

    # Strip the template-header banner from each 5/10/15-min snapshot too.
    # cpp uses these snapshots as the prediction target (y_true) and as
    # distractors, so the banner is just token waste there as well.
    cleaned_snapshots = {}
    for horizon, snap in (rec.get("snapshots") or {}).items():
        if snap is None:
            cleaned_snapshots[horizon] = None
            continue
        s = dict(snap)
        if isinstance(s.get("code"), str):
            s["code"] = strip_template_header(s["code"])
        cleaned_snapshots[horizon] = s

    out = {
        "user_id": uid,
        "target_q_id": target_q_id,
        "target_pset": rec.get("target_pset"),
        "target_quarter": target_quarter,
        "target_first_edit_ts": rec["target_first_edit_ts"],
        "target_elapsed_minutes": rec.get("target_elapsed_minutes"),
        "snapshots": cleaned_snapshots,
        "narrative": narrative,
        "narrative_char_count": len(narrative),
        "narrative_truncated": truncated,
        "n_window_events": len(window_runs),
        "n_kept_events": kept,
        "sampled_code_count": kept,        # FalconCode is all-code submissions
        "sampled_numeric_count": 0,        # no numeric problems here
        "n_unique_questions": n_unique_problems,
        "n_unique_psets": 0,               # FalconCode has no pset concept
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".json.tmp")
    with open(tmp, "w") as f:
        json.dump(out, f, indent=2)
    tmp.replace(out_path)
    return ("ok", uid)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-set", required=True,
                    help="Bucket name, e.g. falconcode_fa21_popularnames.")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    # Read dataset.json (or sample one set_path) to determine the term.
    bucket_dir = EVAL_ROOT / args.eval_set
    sets_dir = bucket_dir / "sets"
    set_files = sorted(sets_dir.glob("*.json"))
    if args.limit:
        set_files = set_files[: args.limit]
    if not set_files:
        print(f"No set files under {sets_dir}")
        return

    # Term comes from the first set record.
    first_rec = json.load(open(set_files[0]))
    target_quarter = first_rec["target_quarter"]
    course_id = TERM_TO_COURSE_ID[target_quarter]

    # Which hashes will we need? Streaming code_samples.csv for the full
    # affected-student set is the dominant cost, so we collect everything
    # once.
    print(f"Loading runs for term {target_quarter} (course_id={course_id}) ...")
    by_student = load_runs_for_course(course_id)
    print(f"  loaded {len(by_student):,} students")

    print("Identifying lookback hashes needed ...")
    needed = set()
    for f in set_files:
        rec = json.load(open(f))
        uid = rec["user_id"]
        target_q_id = rec["target_q_id"]
        t0 = parse_ts(rec["target_first_edit_ts"])
        runs = by_student.get(uid) or []
        win_start = t0 - timedelta(days=LOOKBACK_DAYS)
        for r in runs:
            if r["problem_id"] == target_q_id:
                continue
            if win_start <= r["ts"] < t0:
                needed.add(r["code_hash"])
    print(f"  need {len(needed):,} unique source blobs")

    print("Loading problem metadata ...")
    problem_type = load_problem_meta()

    print("Scanning code_samples.csv ...")
    hash_to_src = {}
    csv_path = FALCON_DATA_ROOT / "falconcode_v1_code_samples.csv"
    remaining = set(needed)
    pbar = tqdm(total=len(remaining), desc="code_samples")
    with open(csv_path) as f:
        for row in csv.DictReader(f):
            h = row["hash"]
            if h in remaining:
                hash_to_src[h] = row["source_code"]
                remaining.discard(h)
                pbar.update(1)
                if not remaining:
                    break
    pbar.close()
    print(f"  resolved {len(hash_to_src):,} / {len(needed):,} blobs")

    counts = {"ok": 0, "skipped": 0, "missing_runs": 0}
    for f in tqdm(set_files, desc="preprocess"):
        status, _ = preprocess_one(f, by_student, hash_to_src, problem_type, args.force)
        counts[status] = counts.get(status, 0) + 1
    print(f"  ok:               {counts.get('ok', 0)}")
    print(f"  skipped (exists): {counts.get('skipped', 0)}")
    print(f"  missing_runs:     {counts.get('missing_runs', 0)}")


if __name__ == "__main__":
    main()
