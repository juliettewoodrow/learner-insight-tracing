"""
handle_data/falconcode/build_uid_splits.py -- carve uid splits for FalconCode eval buckets.

Mirrors handle_data/cs109/build_uid_splits.py. Splits are alphabetical (no
randomness) so the same uids land in the same bucket on every rebuild.

    train_50:      first 50 alphabetical uids
    validation:    next 75 uids
    test:          remainder
    eligible:      everyone with a preprocessed file
    ignore:        empty by default

Usage:
    python handle_data/falconcode/build_uid_splits.py --bucket falconcode_fa21_popularnames
    python handle_data/falconcode/build_uid_splits.py --all
"""

import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVAL_ROOT = PROJECT_ROOT / "eval"

DEFAULT_TRAIN_N = 50
DEFAULT_VAL_N = 300        # FalconCode fa21 cohorts are 200-450 eligible per bucket


def build_splits(bucket, train_n, val_n):
    pre_dir = EVAL_ROOT / bucket / "preprocessed"
    uids_dir = EVAL_ROOT / bucket / "uids"
    if not pre_dir.exists():
        raise FileNotFoundError(f"No preprocessed dir at {pre_dir}; run preprocess first.")
    uids_dir.mkdir(parents=True, exist_ok=True)

    uids = sorted(p.stem for p in pre_dir.glob("*.json") if not p.name.startswith("_"))
    n = len(uids)

    # If the cohort is too small for train_n + val_n, cap validation at whatever
    # is left after the training slice and emit an empty test set. Matches how
    # cs109 handles small cohorts.
    available_for_val = max(0, n - train_n)
    effective_val_n = min(val_n, available_for_val)
    if effective_val_n < val_n:
        print(f"  NOTE: {bucket} has only {n} uids; capping validation at "
              f"{effective_val_n} (requested {val_n}). test will be empty.")

    train = uids[:train_n]
    validation = uids[train_n: train_n + effective_val_n]
    test = uids[train_n + effective_val_n:]

    if not validation:
        raise ValueError(
            f"{bucket}: only {n} uids available, can't carve "
            f"train_{train_n} + validation_{val_n}. Lower --train-n."
        )

    written = {}
    for name, lst in [
        ("train_50", train),
        ("validation", validation),
        ("test", test),
        ("eligible", uids),
        ("ignore", []),
    ]:
        out = uids_dir / f"{name}.json"
        with open(out, "w") as f:
            json.dump(lst, f, indent=2)
        written[name] = len(lst)

    print(f"{bucket}: total {n} uids -> "
          f"train_50={written['train_50']}  validation={written['validation']}  "
          f"test={written['test']}  eligible={written['eligible']}  "
          f"ignore={written['ignore']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", action="append", default=[],
                    help="Bucket name; pass multiple times. Use --all to do every FalconCode bucket.")
    ap.add_argument("--all", action="store_true",
                    help="Build splits for every falconcode_* eval bucket under eval/ "
                         "(skips support pools).")
    ap.add_argument("--train-n", type=int, default=DEFAULT_TRAIN_N)
    ap.add_argument("--val-n", type=int, default=DEFAULT_VAL_N)
    args = ap.parse_args()

    buckets = list(args.bucket)
    if args.all:
        for p in sorted(EVAL_ROOT.glob("falconcode_*")):
            if not p.is_dir():
                continue
            if p.name.endswith("_pool"):
                continue
            buckets.append(p.name)
    if not buckets:
        ap.error("Pass at least one --bucket or use --all.")

    seen = set()
    for b in buckets:
        if b in seen:
            continue
        seen.add(b)
        build_splits(b, args.train_n, args.val_n)


if __name__ == "__main__":
    main()
