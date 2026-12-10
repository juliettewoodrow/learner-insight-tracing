"""
score.py (was score_flat.py before the 2026-11-03 reorg) -- flattens (method, student) into ONE
parallel queue across all methods, for SAME-scorers only.

Why: score.py's same-scorer path (cpp, fast_rubric_*, pmi_same, logpyx_same,
cpp_english_desc, cpp_conceptual, ...) loops methods sequentially. With long-
tailed Flex-queue latencies, a slow student at the end of method A blocks
every worker from starting method B. Flattening the queue eliminates all
but one tail wait per sweep.

Mixed scorers (rubric, pmi_mixed, logpyx_mixed) already do one flat student
loop, so this script refuses them -- use score.py for those.

Same CLI and same on-disk output as score.py. Atomic per-worker writes ->
Ctrl-C loses at most one in-flight student per worker.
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
from reporting.aggregate import summarize, print_single_run, plot_methods, load_results
from utils import llm
from utils import datasets as ds
from utils.parallel import atomic_write_json
from utils.pool import load_pool, load_preprocessed
from utils.token_tracker import tracker

load_dotenv(Path(__file__).resolve().parent / ".env")

STATS_INTERVAL_SEC = 30

SAME_SCORERS = (
    "pmi_same", "logpyx_same", "cpp", "conditional_summary",
    "cpp_english_desc", "cpp_future_narrative",
    "cpp_english_desc_15min", "cpp_future_narrative_15min",
    "cpp_conceptual", "cpp_conceptual_60min", "cpp_summary",
)


def _is_same_scorer(name):
    return name in SAME_SCORERS or name.startswith("fast_rubric")


def _resolve_method_dirs(bucket, method_args):
    """Same as score.py: prefix-match short method names to full dir names."""
    root = ds.summaries_dir(bucket)
    if not root.exists():
        return None, f"No summaries for bucket '{bucket}' ({root} missing)."
    available = sorted([d.name for d in root.iterdir() if d.is_dir()])
    resolved = []
    for m in method_args:
        if m == "full_history":
            resolved.append(m)
            continue
        if m in available:
            resolved.append(m)
            continue
        candidates = [a for a in available if a == m or a.startswith(f"{m}__")]
        if len(candidates) == 1:
            resolved.append(candidates[0])
        elif len(candidates) == 0:
            return None, (f"No summary dir for method '{m}' under {root}. "
                          f"Available: {available}.")
        else:
            return None, f"Ambiguous '{m}' -> {candidates}. Pass full dir name."
    return resolved, None


def _apply_config_file(args, config_path):
    with open(config_path) as f:
        cfg = json.load(f)
    for k, v in cfg.items():
        k_attr = k.replace("-", "_")
        if getattr(args, k_attr, None) in (None, False, []):
            setattr(args, k_attr, v)
    return args


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scorer")
    ap.add_argument("methods", nargs="*")
    ap.add_argument("--eval-set", default=None)
    ap.add_argument("--methods-csv", default=None)
    ap.add_argument("--critic", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=None,
                    help="thread pool size applied to the WHOLE flat queue")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--snapshot", default="5min", choices=["5min", "10min", "15min"])
    ap.add_argument("--horizons", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--eligible-uids", default=None)
    ap.add_argument("--config", default=None)
    ap.add_argument("--run", default=None)
    ap.add_argument("--scores-subdir", default=None)
    ap.add_argument("--stats-interval", type=float, default=STATS_INTERVAL_SEC,
                    help="seconds between per-method stats prints (default 30)")
    args = ap.parse_args()

    if args.config:
        args = _apply_config_file(args, args.config)

    if not _is_same_scorer(args.scorer):
        print(f"ERROR: score_flat.py only supports same-scorers "
              f"(pmi_same, logpyx_same, cpp*, fast_rubric*). "
              f"For '{args.scorer}', use score.py -- it already does a single "
              f"flat student loop.", file=sys.stderr)
        sys.exit(1)

    if not args.eval_set:
        try:
            args.eval_set = ds.auto_detect_eval_bucket()
            print(f"  (auto-detected --eval-set {args.eval_set})")
        except RuntimeError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            sys.exit(1)

    try:
        scorer = importlib.import_module(f"scorers.{args.scorer}")
    except ModuleNotFoundError as e:
        print(f"ERROR: could not import scorers.{args.scorer}: {e}", file=sys.stderr)
        sys.exit(1)

    critic = args.critic or getattr(scorer, "DEFAULT_CRITIC")

    workers = args.workers
    if workers is None:
        if llm.detect_api(critic) == "anthropic":
            workers = 6
        elif critic == "gemini-3-flash-preview":
            workers = 20
        else:
            workers = 10

    raw_methods = list(args.methods or [])
    if args.methods_csv:
        raw_methods.extend(m.strip() for m in args.methods_csv.split(",") if m.strip())
    if len(raw_methods) == 1 and "," in raw_methods[0]:
        raw_methods = [m.strip() for m in raw_methods[0].split(",") if m.strip()]
    if not raw_methods:
        print("ERROR: no methods given.", file=sys.stderr)
        sys.exit(1)

    bucket = args.run or args.eval_set
    methods, err = _resolve_method_dirs(bucket, raw_methods)
    if err:
        print(f"ERROR: {err}", file=sys.stderr)
        sys.exit(1)

    critic_subdir = args.scores_subdir or critic.removesuffix("-preview")
    run_slug = args.scorer + (f"__{args.tag}" if args.tag else "")
    out_dir = ds.scores_dir(bucket, run_slug, subdir=critic_subdir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Eligible uids (same fallback chain as score.py).
    eligible = None
    if args.eligible_uids:
        elig_path = args.eligible_uids
        if Path(elig_path).exists():
            with open(elig_path) as f:
                eligible = set(json.load(f))
    else:
        uids_dir = ds.uids_dir(args.eval_set)
        candidates = []
        cfg = ds.load_config(args.eval_set) or {}
        val_basename = (cfg.get("splits") or {}).get("validation")
        if val_basename:
            candidates.append(uids_dir / f"{val_basename}.json")
        candidates += [
            uids_dir / "validation_300.json",
            uids_dir / "eligible_uids_first300.json",
            uids_dir / "eligible.json",
            uids_dir / "eligible_uids.json",
        ]
        elig_path = None
        for p in candidates:
            if p.exists():
                elig_path = str(p)
                with open(p) as f:
                    eligible = set(json.load(f))
                break

    print(f"  scorer        : {args.scorer}")
    print(f"  eval set      : {args.eval_set}")
    print(f"  methods       : {methods}")
    print(f"  critic        : {critic}")
    print(f"  workers       : {workers}  (flat queue across all methods)")
    print(f"  output dir    : {out_dir}")
    if eligible is not None:
        print(f"  eligible uids : {elig_path} ({len(eligible)} uids)")
    print()

    summaries_dir = ds.summaries_dir(bucket)

    # Shared distractor pool for cpp (built from preprocessed; independent of
    # which methods are being scored).
    distractor_pool_records = None
    if args.scorer == "cpp" and eligible is not None:
        preprocessed = load_preprocessed(args.eval_set, eligible_uids=eligible)
        distractor_pool_records = [
            {"user_id": r["user_id"], "snapshots": r.get("snapshots")}
            for r in preprocessed
        ]
        print(f"  distractor pool: {len(distractor_pool_records)} students "
              f"(from preprocessed)")

    # Transformed-future distractor pool for cpp_english_desc / cpp_conceptual /
    # cpp_future_narrative variants.
    transform_name = getattr(scorer, "TRANSFORM_NAME", None)
    transform_scorers = {
        "cpp_english_desc", "cpp_future_narrative",
        "cpp_english_desc_15min", "cpp_future_narrative_15min",
        "cpp_conceptual", "cpp_conceptual_60min",
    }
    if args.scorer in transform_scorers:
        if not transform_name:
            print(f"ERROR: scorer {args.scorer} missing TRANSFORM_NAME",
                  file=sys.stderr)
            sys.exit(1)
        futures_root = ds.futures_dir(args.eval_set, transform_name)
        if not futures_root.exists():
            print(f"ERROR: {futures_root} does not exist. Run "
                  f"`python compute_future.py {transform_name} "
                  f"--eval-set {args.eval_set}` first.", file=sys.stderr)
            sys.exit(1)
        distractor_pool_records = []
        missing_text = 0
        for p in sorted(futures_root.glob("*.json")):
            if p.stem == "manifest":
                continue
            if eligible is not None and p.stem not in eligible:
                continue
            try:
                with open(p) as f:
                    fut = json.load(f)
            except (json.JSONDecodeError, OSError):
                missing_text += 1
                continue
            text = fut.get("text")
            if not text:
                missing_text += 1
                continue
            distractor_pool_records.append({
                "user_id": fut.get("user_id", p.stem),
                "future_text": text,
            })
        print(f"  distractor pool: {len(distractor_pool_records)} from "
              f"futures/{transform_name}/ ({missing_text} skipped)")

    # Per-method setup: pool, method_dir, precomputed, to_process. Done upfront
    # so the flat queue can be built with full context per task.
    per_method = []
    for m in methods:
        method_dir = out_dir / m
        method_dir.mkdir(parents=True, exist_ok=True)
        pool = load_pool(args.eval_set, [m], summaries_dir=summaries_dir,
                         eligible_uids=eligible, snapshot_key=args.snapshot)
        if args.scorer in transform_scorers:
            text_by_uid = {r["user_id"]: r["future_text"]
                           for r in distractor_pool_records}
            before = len(pool)
            for rec in pool:
                rec["future_text"] = text_by_uid.get(rec["user_id"])
            pool = [r for r in pool if r.get("future_text")]
            dropped = before - len(pool)
            if dropped:
                print(f"  [{m}] dropped {dropped} focal students missing "
                      f"futures/{transform_name}/ text")

        to_process = pool if args.limit is None else pool[:args.limit]
        already_done_uids = {p.stem for p in method_dir.glob("*.json")
                             if p.stem != "manifest"}
        if args.force:
            new_work = list(to_process)
        else:
            new_work = [r for r in to_process if r["user_id"] not in already_done_uids]

        precomputed = {}
        if args.scorer == "pmi_same":
            precomputed["marginal_prefixes"] = scorer.build_marginal_prefixes(pool, [m])
        cpp_like = {"cpp", "conditional_summary"} | transform_scorers
        if args.scorer in cpp_like and args.horizons:
            precomputed["horizons"] = [h.strip() for h in args.horizons.split(",") if h.strip()]
        if args.scorer == "cpp" and distractor_pool_records is not None:
            precomputed["distractor_pool"] = distractor_pool_records
        if args.scorer in transform_scorers and distractor_pool_records is not None:
            precomputed["distractor_pool"] = distractor_pool_records

        per_method.append({
            "name": m,
            "method_dir": method_dir,
            "pool": pool,
            "precomputed": precomputed,
            "to_process": new_work,
            "already_done": len(to_process) - len(new_work),
            "total_in_scope": len(to_process),
        })
        print(f"  [{m}] pool={len(pool)} already_done={len(to_process) - len(new_work)} "
              f"to_process={len(new_work)}")
    print()

    # Flat task list.
    tasks = []
    for pm in per_method:
        for record in pm["to_process"]:
            tasks.append((pm, record))

    if not tasks:
        print("  nothing to do (all methods/students already scored).")
        _finish(per_method, out_dir, args, scorer, critic, methods)
        return

    done_counter = {pm["name"]: 0 for pm in per_method}
    error_counter = {pm["name"]: 0 for pm in per_method}
    counter_lock = threading.Lock()

    def worker(task):
        pm, record = task
        uid = record["user_id"]
        out_path = pm["method_dir"] / f"{uid}.json"
        if out_path.exists() and not args.force:
            return pm["name"], uid, None
        result = None
        for attempt in range(3):
            try:
                result = scorer.score_one(
                    record, pm["pool"], [pm["name"]], critic,
                    force_refresh=(attempt > 0),
                    **pm["precomputed"],
                )
                break
            except (ValueError, json.JSONDecodeError) as e:
                if attempt == 2:
                    return pm["name"], uid, ("parse_fail", str(e))
        if result is None:
            return pm["name"], uid, ("parse_fail", "no result")
        atomic_write_json(out_path, result)
        return pm["name"], uid, result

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
        with tqdm(total=len(tasks), desc=f"score_flat:{args.scorer}",
                  unit="task", mininterval=0.5) as pbar:
            for fut in as_completed(futures):
                task = futures[fut]
                pm = task[0]
                try:
                    method_name, uid, outcome = fut.result()
                    if isinstance(outcome, tuple) and outcome and outcome[0] == "parse_fail":
                        with counter_lock:
                            error_counter[method_name] += 1
                        tqdm.write(f"  WARNING: {method_name}/{uid} "
                                   f"skipped after 3 parse failures")
                    else:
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
        _finish(per_method, out_dir, args, scorer, critic, methods)
        tracker.print_summary(critic)
        raise
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    print(stats_line())
    _finish(per_method, out_dir, args, scorer, critic, methods)
    tracker.print_summary(critic)
    print(f"\n  Results at: {out_dir}/")


def _finish(per_method, out_dir, args, scorer, critic, methods):
    """Per-method manifests + top-level manifest + aggregate + plot."""
    for pm in per_method:
        method_manifest = {
            "kind": "scores",
            "scorer": args.scorer,
            "scoring_mode": getattr(scorer, "SCORING_MODE", args.scorer),
            "method": pm["name"],
            "critic": critic,
            "critic_slug": llm.slug(critic),
            "eval_set": args.eval_set,
            "snapshot": args.snapshot,
            "score_key": getattr(scorer, "SCORE_KEY", None),
            "pool_size": len(pm["pool"]),
            "last_run_ts": datetime.now().isoformat(timespec="seconds"),
            "n_students": sum(1 for _ in pm["method_dir"].glob("*.json")
                              if _.stem != "manifest"),
            "via": "score_flat",
        }
        atomic_write_json(pm["method_dir"] / "manifest.json", method_manifest)

    present_methods = sorted(p.name for p in out_dir.iterdir() if p.is_dir())
    top_manifest = {
        "kind": "scores",
        "scorer": args.scorer,
        "layout": "per-method-subdirs",
        "critic": critic,
        "critic_slug": llm.slug(critic),
        "eval_set": args.eval_set,
        "methods_present": present_methods,
        "last_run_ts": datetime.now().isoformat(timespec="seconds"),
        "via": "score_flat",
    }
    atomic_write_json(out_dir / "manifest.json", top_manifest)

    final = load_results(out_dir)
    summary = summarize(final)
    json_safe = {k: v for k, v in summary.items() if not k.startswith("_")}
    atomic_write_json(out_dir / "aggregate.json", json_safe)
    print_single_run(summary, out_dir)
    plot_dir = out_dir.parent / "plots" / out_dir.name
    plot_dir.mkdir(parents=True, exist_ok=True)
    saved = plot_methods(summary, out_dir, plot_dir / "comparison.png")
    if saved:
        print(f"\n  Plot saved: {saved}")


if __name__ == "__main__":
    main()
