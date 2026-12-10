"""
generate.py (was generate_flat.py before the 2026-11-03 reorg) -- flattens (method, student) into ONE
parallel queue across all methods.

Why: generate.py loops methods sequentially -- one slow student at the tail
of method A blocks every worker from starting method B. This version
interleaves so the tail wait happens at most once for the whole sweep.

Same CLI and same on-disk output format as generate.py (per-method dirs,
per-student json, per-method manifest). Atomic per-worker writes -> Ctrl-C
loses at most one in-flight student per worker.

Progress: one tqdm bar with total = sum of to-process across methods, plus
a per-method stats line printed every ~30s.
"""

import argparse
import importlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import llm
from utils import datasets as ds
from utils.parallel import atomic_write_json
from utils.pool import load_preprocessed
from utils.token_tracker import tracker

load_dotenv(Path(__file__).resolve().parent / ".env")

STATS_INTERVAL_SEC = 30


def _apply_config_file(args, config_path):
    with open(config_path) as f:
        cfg = json.load(f)
    for k, v in cfg.items():
        k_attr = k.replace("-", "_")
        if getattr(args, k_attr, None) in (None, False):
            setattr(args, k_attr, v)
    return args


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("methods", nargs="+")
    ap.add_argument("--eval-set", default=None)
    ap.add_argument("--model", default=None,
                    help="override every method's DEFAULT_MODEL")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=None,
                    help="thread pool size, applied to the WHOLE flat queue "
                         "(default: 10, or 20 for gemini-3-flash, 6 for anthropic)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--eligible-uids", default=None)
    ap.add_argument("--ignore-uids", default=None)
    ap.add_argument("--config", default=None)
    ap.add_argument("--run", default=None,
                    help="output bucket name (default: same as --eval-set)")
    ap.add_argument("--stats-interval", type=float, default=STATS_INTERVAL_SEC,
                    help="seconds between per-method stats prints (default 30)")
    args = ap.parse_args()

    if args.config:
        args = _apply_config_file(args, args.config)

    if not args.eval_set:
        try:
            args.eval_set = ds.auto_detect_eval_bucket()
            print(f"  (auto-detected --eval-set {args.eval_set})")
        except RuntimeError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            sys.exit(1)

    # uid filters (same logic as generate.py)
    def _read_uids(path, default):
        path = path or default
        if path and Path(path).exists():
            with open(path) as f:
                return set(json.load(f))
        return None

    uids_dir = ds.uids_dir(args.eval_set)
    default_eligible = uids_dir / "eligible.json"
    if not default_eligible.exists():
        default_eligible = uids_dir / "eligible_uids.json"
    default_ignore = uids_dir / "ignore.json"
    if not default_ignore.exists():
        default_ignore = uids_dir / "ignore_uids.json"

    eligible_uids = _read_uids(args.eligible_uids, str(default_eligible))
    ignore_uids = _read_uids(args.ignore_uids, str(default_ignore)) or set()

    students_all = load_preprocessed(
        args.eval_set,
        eligible_uids=eligible_uids,
        ignore_uids=ignore_uids,
    )
    if args.limit is not None:
        students_all = students_all[:args.limit]

    brief   = ds.get_brief(args.eval_set)
    context = ds.get_context(args.eval_set)
    support = ds.get_support_set(args.eval_set)
    for s in students_all:
        s["_bucket"] = args.eval_set
        if brief   is not None: s["_assignment_brief"] = brief
        if context is not None: s["_course_context"]   = context
        if support is not None: s["_support_set"]      = support

    # Per-method setup: import module, compute out_dir, build to-process list.
    # We do this upfront so the tqdm total is accurate and so we know exactly
    # how many tasks per method for the stats line.
    bucket = args.run or args.eval_set
    per_method = []  # list of dicts
    for method_name in args.methods:
        try:
            module = importlib.import_module(f"methods.{method_name}")
        except ModuleNotFoundError as e:
            print(f"ERROR: could not import methods.{method_name}: {e}",
                  file=sys.stderr)
            sys.exit(1)

        model = args.model or getattr(module, "DEFAULT_MODEL", None)
        default_model = getattr(module, "DEFAULT_MODEL", None)
        run_name = method_name if (model is None or model == default_model) \
                                else f"{method_name}__{llm.slug(model)}"
        out_dir = ds.summaries_dir(bucket, run_name)
        out_dir.mkdir(parents=True, exist_ok=True)

        already_done = {s["user_id"] for s in students_all
                        if (out_dir / f"{s['user_id']}.json").exists()}
        if args.force:
            to_process = list(students_all)
        else:
            to_process = [s for s in students_all
                          if s["user_id"] not in already_done]

        per_method.append({
            "name": method_name,
            "module": module,
            "model": model,
            "out_dir": out_dir,
            "total": len(students_all),
            "already_done": len(already_done),
            "to_process": to_process,
        })

    # Workers default: based on the FIRST method's model (since they're usually
    # all the same anyway).
    workers = args.workers
    if workers is None:
        first_model = per_method[0]["model"]
        if first_model and llm.detect_api(first_model) == "anthropic":
            workers = 6
        elif first_model == "gemini-3-flash-preview":
            workers = 20
        else:
            workers = 10

    print(f"  eval set      : {args.eval_set}"
          + ("" if not args.run else f"  (output bucket: {args.run})"))
    print(f"  methods       : {args.methods}")
    print(f"  total students: {len(students_all)}"
          + (f" (limit {args.limit})" if args.limit else ""))
    if eligible_uids is not None:
        src = args.eligible_uids or f"eval/sets/{args.eval_set}/eligible_uids.json"
        print(f"  eligible uids : {src} ({len(eligible_uids)} uids)")
    print(f"  workers       : {workers}  (flat queue across all methods)")
    for pm in per_method:
        print(f"    [{pm['name']}] model={pm['model']}  "
              f"already_done={pm['already_done']}  to_process={len(pm['to_process'])}  "
              f"out_dir={pm['out_dir']}")
    print()

    # Build the flat task list: one entry per (method, student) pair that
    # still needs work.
    tasks = []
    for pm in per_method:
        for student in pm["to_process"]:
            tasks.append((pm, student))

    if not tasks:
        print("  nothing to do (all methods/students already on disk).")
        _write_all_manifests(per_method, args)
        models_used = {pm["model"] for pm in per_method}
        tracker.print_summary(next(iter(models_used)) if len(models_used) == 1 else None)
        return

    # Per-method completion counter (thread-safe).
    done_counter = {pm["name"]: 0 for pm in per_method}
    error_counter = {pm["name"]: 0 for pm in per_method}
    counter_lock = threading.Lock()

    def worker(task):
        pm, student = task
        uid = student["user_id"]
        out_path = pm["out_dir"] / f"{uid}.json"
        if out_path.exists() and not args.force:
            return pm["name"], uid, None
        result = pm["module"].generate(student, pm["model"])
        record = {
            "user_id": uid,
            "method": pm["name"],
            "model": pm["model"],
            "eval_set": args.eval_set,
        }
        if isinstance(result, str):
            record["summary"] = result
        elif isinstance(result, dict):
            if "summary" not in result:
                raise ValueError(
                    f"method {pm['name']} returned a dict without 'summary' key"
                )
            record.update(result)
        else:
            raise TypeError(
                f"method {pm['name']} must return str or dict, "
                f"got {type(result).__name__}"
            )
        atomic_write_json(out_path, record)
        return pm["name"], uid, record

    def stats_line():
        parts = []
        with counter_lock:
            for pm in per_method:
                name = pm["name"]
                d = done_counter[name]
                e = error_counter[name]
                tot = len(pm["to_process"])
                tag = f"{d}/{tot}"
                if e:
                    tag += f" ({e} err)"
                parts.append(f"{name}: {tag}")
        return "  [stats] " + "   ".join(parts)

    executor = ThreadPoolExecutor(max_workers=workers)
    futures = {executor.submit(worker, t): t for t in tasks}
    last_stats = time.monotonic()

    try:
        with tqdm(total=len(tasks), desc="generate_flat",
                  unit="task", mininterval=0.5) as pbar:
            for fut in as_completed(futures):
                task = futures[fut]
                pm = task[0]
                try:
                    method_name, uid, _ = fut.result()
                    with counter_lock:
                        done_counter[method_name] += 1
                except Exception as e:
                    uid = task[1]["user_id"]
                    with counter_lock:
                        error_counter[pm["name"]] += 1
                    tqdm.write(
                        f"  [error {pm['name']}/{uid}] "
                        f"{type(e).__name__}: {e}"
                    )
                pbar.update(1)

                now = time.monotonic()
                if now - last_stats >= args.stats_interval:
                    tqdm.write(stats_line())
                    last_stats = now
    except KeyboardInterrupt:
        print("\n  Interrupt -- cancelling pending work "
              "(in-flight calls will still finish)...")
        executor.shutdown(wait=False, cancel_futures=True)
        tqdm.write(stats_line())
        _write_all_manifests(per_method, args)
        models_used = {pm["model"] for pm in per_method}
        tracker.print_summary(next(iter(models_used)) if len(models_used) == 1 else None)
        raise
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    # Final stats line so the user sees the per-method breakdown after the bar.
    print(stats_line())

    _write_all_manifests(per_method, args)

    # Single-model cost when every method shared a model.
    models_used = {pm["model"] for pm in per_method}
    tracker.print_summary(next(iter(models_used)) if len(models_used) == 1 else None)


def _write_all_manifests(per_method, args):
    """Per-method manifest, mirroring generate.py's manifest schema."""
    for pm in per_method:
        out_dir = pm["out_dir"]
        manifest_path = out_dir / "manifest.json"
        existing = {}
        if manifest_path.exists():
            try:
                with open(manifest_path) as f:
                    existing = json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        manifest = {
            "kind": "summaries",
            "method": pm["name"],
            "model": pm["model"],
            "model_slug": llm.slug(pm["model"]) if pm["model"] else None,
            "eval_set": args.eval_set,
            "last_run_ts": datetime.now().isoformat(timespec="seconds"),
            "n_students_in_dir": sum(1 for p in out_dir.glob("*.json")
                                     if p.name != "manifest.json"),
            "max_summary_words": getattr(pm["module"], "MAX_SUMMARY_WORDS", None),
            "runs": existing.get("runs", []) + [{
                "ts": datetime.now().isoformat(timespec="seconds"),
                "limit": args.limit,
                "force": args.force,
                "n_processed": len(pm["to_process"]),
                "eligible_uids": args.eligible_uids,
                "via": "generate_flat",
            }],
        }
        atomic_write_json(manifest_path, manifest)


if __name__ == "__main__":
    main()
