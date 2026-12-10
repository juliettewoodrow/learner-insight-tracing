"""
handle_data/falconcode/loader.py -- shared in-memory lookups for the FalconCode
v1 CSV dump.

The CSV layout (data/falconcode/falconcode_v1_*.csv) is a relational dump:
  - falconcode_v1_table_courses.csv         3 rows
  - falconcode_v1_table_students.csv      1,577 rows
  - falconcode_v1_table_problems.csv      ~660 rows  (per-course assignment list)
  - falconcode_v1_table_runs.csv      1,433,323 rows  (one row = one submission)
  - falconcode_v1_code_samples.csv      ~700k rows   (hash -> source_code)

Run-level operations (build_eval, preprocess, build_pool) all need three
lookups:
  (a) problem metadata           -- problem_type[(course_id, problem_id)]
  (b) every student's run trace  -- runs_by_cs[(course_id, student_id)]
  (c) code by hash               -- hash_to_src[code_hash]

(a) and (b) load fast (the smaller CSVs). (c) is the 2.5 GB lookup -- we
stream code_samples.csv once and only keep hashes referenced by the runs
we actually care about, then optionally cache to a pickle so repeat runs
don't re-scan the big file.

Cache file: data/falconcode/_hash_cache/<scope_name>.pkl
"""

import csv
import pickle
import sys
import time
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(sys.maxsize)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR     = PROJECT_ROOT / "data" / "falconcode"
CACHE_DIR    = DATA_DIR / "_hash_cache"

# Three CS110 terms in FalconCode v1:
TERM_LABEL = {"2": "sp21", "3": "fa21", "4": "sp22"}


def _csv_path(name):
    return DATA_DIR / f"falconcode_v1_{name}.csv"


# ----- problems table -----

def load_problems():
    """Return {(course_id, problem_id): {full_row}}."""
    out = {}
    with open(_csv_path("table_problems")) as f:
        for row in csv.DictReader(f):
            out[(row["course_id"], row["id"])] = row
    return out


# ----- runs table -----

def load_runs_grouped(course_filter=None):
    """Return {(course_id, student_id): [run_row, run_row, ...]} sorted by ts.

    Each value is sorted by timestamp ascending. If course_filter is given
    (e.g. "3" for fa21), restrict to that course only -- saves memory and
    speeds the build.
    """
    print(f"Loading runs"
          + (f" (course={course_filter})" if course_filter else "")
          + " ...")
    t0 = time.time()
    by_cs = defaultdict(list)
    with open(_csv_path("table_runs")) as f:
        for row in csv.DictReader(f):
            if course_filter is not None and row["course_id"] != course_filter:
                continue
            by_cs[(row["course_id"], row["student_id"])].append(row)
    # Sort each student's runs by timestamp.
    for k in by_cs:
        by_cs[k].sort(key=lambda r: r["timestamp"])
    print(f"  {sum(len(v) for v in by_cs.values()):,} rows"
          f" -> {len(by_cs):,} (course, student) pairs"
          f"  ({time.time()-t0:.1f}s)")
    return by_cs


# ----- students table -----

def load_students():
    """Return {(course_id, student_id): {row}}. Demographics only -- not used by
    the build pipeline yet but handy for downstream analyses."""
    out = {}
    with open(_csv_path("table_students")) as f:
        for row in csv.DictReader(f):
            out[(row["course_id"], row["id"])] = row
    return out


# ----- code_samples lookup (the big one) -----

def load_hash_to_source(needed_hashes, scope_name, force=False):
    """Stream code_samples.csv once and return {hash: source_code} for every
    requested hash. Cached at data/falconcode/_hash_cache/<scope_name>.pkl.

    scope_name should be a stable string that names the request set -- if
    you re-run the pipeline with the same scope the cache is reused. Pass
    force=True to rebuild.
    """
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"{scope_name}.pkl"
    needed = set(needed_hashes)

    if cache_path.exists() and not force:
        with open(cache_path, "rb") as f:
            cached = pickle.load(f)
        # If the cache already has every hash we need, reuse it. Otherwise
        # rebuild from scratch -- the scope grew.
        missing = needed - set(cached.keys())
        if not missing:
            print(f"  reusing cached hash lookup {cache_path.name} "
                  f"({len(cached):,} hashes)")
            return {h: cached[h] for h in needed}
        print(f"  cache exists but missing {len(missing):,} hashes; rebuilding")

    print(f"Scanning code_samples.csv for {len(needed):,} hashes "
          f"(this is the 2.5 GB file, takes ~3 min) ...")
    t0 = time.time()
    out = {}
    with open(_csv_path("code_samples")) as f:
        reader = csv.DictReader(f)
        for row in reader:
            h = row["hash"]
            if h in needed:
                out[h] = row["source_code"]
                if len(out) == len(needed):
                    break
    print(f"  found {len(out):,} / {len(needed):,}  ({time.time()-t0:.1f}s)")
    with open(cache_path, "wb") as f:
        pickle.dump(out, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"  cached to {cache_path}")
    return out
