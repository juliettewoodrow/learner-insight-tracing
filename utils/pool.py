"""
pool.py -- Load a student pool for scoring.

A "pool" is a list of records, one per student, with:
    user_id       -- the student uid
    code          -- the 5-minute (or other horizon) snapshot code string
    summaries     -- dict {method_name: summary_text} with at least the methods
                     the caller asked for
    snapshots     -- dict {"5min": {...}|None, "10min": ..., "15min": ...}
    source_path   -- path to the preprocessed JSON on disk
    method_paths  -- dict {method_name: path to that method's summary JSON}

Records are sorted by user_id so seeded draws (distractors, candidate
shuffles) are deterministic regardless of filesystem order.

A student is skipped if the preprocessed file is missing, or if any
requested method has no summary for them.

Path scheme: bucket-first. eval/<bucket>/preprocessed/<uid>.json,
eval/<bucket>/summaries/<method>/<uid>.json.
"""

import json
from pathlib import Path

from utils import datasets as ds


def load_pool(bucket, methods, preprocessed_dir=None, summaries_dir=None,
              eligible_uids=None, snapshot_key="5min"):
    """
    Build a pool for `bucket` pulling summaries for every method in
    `methods` (a list of "{name}__{model_slug}" identifiers -- the
    summary directory names under eval/<bucket>/summaries/).

    Returns a list of records, sorted by user_id.

    preprocessed_dir defaults to eval/<bucket>/preprocessed/
    summaries_dir    defaults to eval/<bucket>/summaries/

    Records carry _assignment_brief / _course_context / _support_set
    when dataset.json provides them, so scorers can read them off the
    record without a separate config lookup.
    """
    preprocessed_dir = Path(preprocessed_dir) if preprocessed_dir else ds.preprocessed_dir(bucket)
    summaries_dir = Path(summaries_dir) if summaries_dir else ds.summaries_dir(bucket)

    # Look up bucket-level config once and annotate each record below.
    brief   = ds.get_brief(bucket)
    context = ds.get_context(bucket)
    support = ds.get_support_set(bucket)

    eligible = set(eligible_uids) if eligible_uids is not None else None

    records = []
    for f in sorted(preprocessed_dir.glob("*.json")):
        if f.stem in ("report", "config", "manifest") or f.stem.startswith("_"):
            continue
        if eligible is not None and f.stem not in eligible:
            continue

        try:
            with open(f) as fp:
                data = json.load(fp)
        except (json.JSONDecodeError, OSError) as e:
            print(f"  WARNING: skipping unreadable file {f.name}: {e}")
            continue

        uid = data["user_id"]

        # Pick the snapshot code for the requested horizon.
        snap = (data.get("snapshots") or {}).get(snapshot_key)
        if snap is None and snapshot_key == "5min":
            snap = data.get("five_min_snapshot")
        if snap is None:
            continue
        code = snap.get("code", "")
        if not code:
            continue

        # Load each method's summary for this student.
        summaries = {}
        method_paths = {}
        missing = False
        for m in methods:
            # full_history is a VIRTUAL method: the "summary" is the
            # preprocessed narrative itself. No summaries-dir entry needed.
            # This keeps the upper-bound TBKS in one place (the preprocessed
            # file) instead of duplicating ~30KB/student in summaries/.
            if m == "full_history":
                text = data.get("narrative", "")
                if not text:
                    missing = True
                    break
                summaries[m] = text
                method_paths[m] = f"<preprocessed:{f.name}#narrative>"
                continue
            mpath = summaries_dir / m / f"{uid}.json"
            if not mpath.exists():
                missing = True
                break
            try:
                with open(mpath) as fp:
                    sdata = json.load(fp)
                text = sdata.get("summary")
                if not text:
                    missing = True
                    break
                summaries[m] = text
                method_paths[m] = str(mpath)
            except (json.JSONDecodeError, OSError):
                missing = True
                break

        if missing:
            continue

        rec = {
            "user_id": uid,
            "code": code,
            "summaries": summaries,
            "snapshots": data.get("snapshots"),
            "narrative": data.get("narrative", ""),  # full 7-day TBKS; needed by cpp_summary
            "source_path": str(f),
            "method_paths": method_paths,
            "_bucket": bucket,                  # let scorers dispatch to per-target prompts
        }
        if brief   is not None: rec["_assignment_brief"] = brief
        if context is not None: rec["_course_context"]   = context
        if support is not None: rec["_support_set"]      = support
        records.append(rec)

    records.sort(key=lambda r: r["user_id"])
    return records


def load_preprocessed(bucket, preprocessed_dir=None, eligible_uids=None,
                      ignore_uids=None):
    """
    Load preprocessed student records (no summaries required). Used by
    generate.py when producing summaries for the first time.

    Returns a list of dicts, sorted by user_id.
    """
    preprocessed_dir = Path(preprocessed_dir) if preprocessed_dir else ds.preprocessed_dir(bucket)

    eligible = set(eligible_uids) if eligible_uids is not None else None
    ignore = set(ignore_uids) if ignore_uids is not None else set()

    records = []
    for f in sorted(preprocessed_dir.glob("*.json")):
        if f.stem in ("report", "config", "manifest") or f.stem.startswith("_"):
            continue
        if eligible is not None and f.stem not in eligible:
            continue
        if f.stem in ignore:
            continue
        try:
            with open(f) as fp:
                data = json.load(fp)
        except (json.JSONDecodeError, OSError) as e:
            print(f"  WARNING: skipping unreadable file {f.name}: {e}")
            continue
        data["_source_path"] = str(f)
        records.append(data)

    records.sort(key=lambda r: r["user_id"])
    return records
