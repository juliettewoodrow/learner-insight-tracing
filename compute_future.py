"""
compute_future.py -- run a target-side transform (under futures/) over an eval set.

    python compute_future.py english_desc_code --eval-set cip5_khansole --limit 5
    python compute_future.py future_narrative   --eval-set cs109_win26_whats_random --limit 5
    python compute_future.py english_desc_code --eval-set cip5_khansole --model gemini-3-flash-preview

TRANSFORM is the name of a file under futures/ (without the .py). Each
file exposes DEFAULT_MODEL and compute(student, model) returning a dict
with keys: text, horizon, source.

Output:
    eval/<bucket>/futures/<transform>/<uid>.json
        {user_id, transform, horizon, text, model, bucket, source}
    eval/<bucket>/futures/<transform>/manifest.json

By default students with a transform already on disk are skipped. Pass
--force to recompute. The LLM cache is not affected by --force; cache
keying on (model + prompt) means an unchanged prompt returns the cached
response for free.
"""

import argparse
import importlib
import json
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import llm
from utils import datasets as ds
from utils.parallel import run_parallel, atomic_write_json
from utils.pool import load_preprocessed
from utils.token_tracker import tracker

load_dotenv(Path(__file__).resolve().parent / ".env")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("transform", help="transform name (file under futures/, no .py)")
    ap.add_argument("--eval-set", default=None,
                    help="bucket name (default: auto-detect when exactly one eval bucket exists)")
    ap.add_argument("--model", default=None,
                    help="override the transform's DEFAULT_MODEL")
    ap.add_argument("--limit", type=int, default=None,
                    help="cap the number of students")
    ap.add_argument("--workers", type=int, default=None,
                    help="thread pool size (default: 10 gemini/openai, 6 anthropic)")
    ap.add_argument("--force", action="store_true",
                    help="recompute transforms already on disk")
    ap.add_argument("--eligible-uids", default=None,
                    help="path to JSON list of uids (default: bucket's validation split)")
    args = ap.parse_args()

    if not args.eval_set:
        try:
            args.eval_set = ds.auto_detect_eval_bucket()
            print(f"  (auto-detected --eval-set {args.eval_set})")
        except RuntimeError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            sys.exit(1)

    try:
        transform_mod = importlib.import_module(f"futures.{args.transform}")
    except ModuleNotFoundError as e:
        print(f"ERROR: could not import futures.{args.transform}: {e}", file=sys.stderr)
        sys.exit(1)

    model = args.model or getattr(transform_mod, "DEFAULT_MODEL", None)
    if model is None:
        print(f"ERROR: futures.{args.transform} has no DEFAULT_MODEL and no --model given",
              file=sys.stderr)
        sys.exit(1)

    if args.workers is None:
        if llm.detect_api(model) == "anthropic":
            args.workers = 6
        elif model == "gemini-3-flash-preview":
            args.workers = 20
        else:
            args.workers = 10

    # Eligible uids: default to the bucket's validation split so smoke runs
    # land on the same students we score CPP on.
    eligible = None
    elig_path = None
    if args.eligible_uids:
        elig_path = args.eligible_uids
        if Path(elig_path).exists():
            with open(elig_path) as f:
                eligible = set(json.load(f))
    else:
        cfg = ds.load_config(args.eval_set) or {}
        val_basename = (cfg.get("splits") or {}).get("validation")
        if val_basename:
            p = ds.uids_dir(args.eval_set) / f"{val_basename}.json"
            if p.exists():
                elig_path = str(p)
                with open(p) as f:
                    eligible = set(json.load(f))

    # Annotate records with bucket-level config (brief, etc.) so transforms
    # can read them off the student dict.
    brief = ds.get_brief(args.eval_set)
    context = ds.get_context(args.eval_set)
    students_all = load_preprocessed(args.eval_set, eligible_uids=eligible)
    for s in students_all:
        s["_bucket"] = args.eval_set
        if brief is not None: s["_assignment_brief"] = brief
        if context is not None: s["_course_context"] = context

    if args.limit is not None:
        students_all = students_all[:args.limit]

    out_dir = ds.futures_dir(args.eval_set, args.transform)
    out_dir.mkdir(parents=True, exist_ok=True)

    already_done = {p.stem for p in out_dir.glob("*.json") if p.stem != "manifest"}
    if args.force:
        to_process = students_all
    else:
        to_process = [s for s in students_all if s["user_id"] not in already_done]

    print(f"  transform     : {args.transform}")
    print(f"  bucket        : {args.eval_set}")
    print(f"  model         : {model}")
    print(f"  eligible uids : {elig_path or '(none -- full preprocessed set)'}"
          + (f" ({len(eligible)} uids)" if eligible is not None else ""))
    print(f"  total         : {len(students_all)}" + (f" (limit {args.limit})" if args.limit else ""))
    print(f"  already done  : {len(students_all) - len(to_process)}")
    print(f"  to process    : {len(to_process)}")
    print(f"  workers       : {args.workers}")
    print(f"  output dir    : {out_dir}")
    print()

    def process_one(student):
        uid = student["user_id"]
        out_path = out_dir / f"{uid}.json"
        if out_path.exists() and not args.force:
            return uid, None
        try:
            result = transform_mod.compute(student, model)
        except (FileNotFoundError, ValueError) as e:
            print(f"  WARNING: skipping {uid}: {e}")
            return uid, None
        record = {
            "user_id": uid,
            "transform": args.transform,
            "model": model,
            "bucket": args.eval_set,
            "ts": datetime.now().isoformat(timespec="seconds"),
            **result,
        }
        atomic_write_json(out_path, record)
        return uid, record

    try:
        run_parallel(to_process, process_one,
                     desc=f"future:{args.transform}",
                     max_workers=args.workers)
    except KeyboardInterrupt:
        print(f"  (interrupted) -- partial progress is on disk; rerun to resume")
        sys.exit(1)

    manifest = {
        "kind": "futures",
        "transform": args.transform,
        "model": model,
        "model_slug": llm.slug(model) if model else None,
        "bucket": args.eval_set,
        "horizon": getattr(transform_mod, "HORIZON", None),
        "last_run_ts": datetime.now().isoformat(timespec="seconds"),
        "n_students_in_dir": sum(1 for p in out_dir.glob("*.json") if p.stem != "manifest"),
    }
    atomic_write_json(out_dir / "manifest.json", manifest)

    tracker.print_summary(model)
    print(f"\n  Results at: {out_dir}/")


if __name__ == "__main__":
    main()
