"""
parallel.py -- ThreadPoolExecutor + tqdm + atomic-write helpers.

Every script that loops over students in parallel uses the same pattern:
submit N futures, poll with tqdm, catch KeyboardInterrupt, print errors,
atomic-write per-student JSONs.

This module packages that pattern as one function: run_parallel.

    run_parallel(records, worker_fn, desc, max_workers=6, on_error=None)
        records     -- iterable of per-item inputs
        worker_fn   -- callable(record) -> (user_id, result_or_None)
                       result is what gets collected. Return None to skip.
        desc        -- tqdm description string
        on_error    -- optional callable(record, exc) invoked on exceptions
                       (default: print a one-line error and continue)

Returns the list of non-None results.

Ctrl-C: unstarted futures are cancelled; in-flight LLM API calls finish
on their threads (Python's ThreadPoolExecutor cannot kill running threads).
A second Ctrl-C during cleanup will exit hard.

Atomic write:
    atomic_write_json(path, obj)
        Write to path.json.tmp then rename to path. Safe under Ctrl-C and
        concurrent readers.
"""

import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from tqdm import tqdm


def run_parallel(records, worker_fn, desc, max_workers=6, on_error=None):
    """
    Run `worker_fn` over `records` in parallel threads, yielding results
    through a tqdm progress bar. worker_fn returns (uid, result) -- uid is
    used for error messages, result (if not None) is appended to the
    returned list.

    Ctrl-C cancels unstarted futures immediately. In-flight calls complete
    on their own threads; the main thread re-raises KeyboardInterrupt so
    the caller can bail out.
    """
    records = list(records)
    results = []

    if not records:
        return results

    def _default_error(rec, exc):
        uid = getattr(rec, "get", lambda *_: None)("user_id") or repr(rec)
        tqdm.write(f"  [error] {uid}: {type(exc).__name__}: {exc}")

    err = on_error or _default_error

    executor = ThreadPoolExecutor(max_workers=max_workers)
    futures = {executor.submit(worker_fn, rec): rec for rec in records}
    try:
        with tqdm(total=len(records), desc=desc, unit="student", mininterval=0.5) as pbar:
            for fut in as_completed(futures):
                rec = futures[fut]
                try:
                    outcome = fut.result()
                except Exception as e:
                    err(rec, e)
                else:
                    if outcome is None:
                        pass
                    elif isinstance(outcome, tuple) and len(outcome) == 2:
                        _, result = outcome
                        if result is not None:
                            results.append(result)
                    else:
                        results.append(outcome)
                pbar.update(1)
    except KeyboardInterrupt:
        print("\n  Interrupt -- cancelling pending work (in-flight calls will still finish)...")
        executor.shutdown(wait=False, cancel_futures=True)
        raise
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    return results


def atomic_write_json(path, obj):
    """Write obj as JSON to path atomically (write to .tmp, then rename)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, "w") as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp_path, path)
