"""
utils/edge_case_uids.py -- compute per-bucket lists of student uids that
trigger contamination edge-cases in the cpp evaluation.

Used by build_scoring_overview.py to offer filter toggles on the overview HTML
("hide students with duplicated 5min code" / "hide students with starter-only
5min code"), and as a standalone JSON dump for inspection.

Two edge-case sets per bucket:

  dup_5min:
      Students whose 5min code text occurs in >= MIN_DUP_GROUP students total
      (i.e. shared with at least MIN_DUP_GROUP - 1 other students in the same
      bucket). The contrastive cpp task degenerates when the same 5min code
      appears as the true label for student A and as a distractor for student
      B -- the critic has no signal to prefer one over the other. Common
      offender: students who only typed enough to keep the starter code (e.g.
      45 cip5_khansole students share the bare Khansole template).

  starter_5min:
      Students whose 5min code is non-empty but very short (under
      STARTER_LEN_CHARS chars), i.e. they opened the IDE but barely typed.
      Predicting the "future" code from a starter snapshot is trivial because
      it's all template; any reasonable summary should land near the modal
      target. Inflates the easy tail of the metric.

Both lists are computed from preprocessed/<uid>.json snapshots[5min].code.
"""

import json
import os
from collections import Counter
from pathlib import Path


# A 5min code that occurs in >= 5 students (= 4 others + self) is treated as
# "duplicated" for filtering purposes. Picked to match the H column in the
# 2026-05-19 edge-case audit (the user explicitly asked about >=4 OTHERS).
MIN_DUP_GROUP = 5

# Below this many characters, the 5min code is almost certainly just assignment
# boilerplate with at most a line or two of student additions. The cip5_khansole
# starter template is ~109 chars, so 200 captures it plus minor edits.
STARTER_LEN_CHARS = 200


def compute_for_bucket(bucket, eval_root="eval"):
    """Return {"dup_5min": [uids...], "starter_5min": [uids...]} for one bucket.

    Both lists are sorted alphabetically. Empty/missing 5min code is NOT in
    either list -- that case is handled by ignore.json upstream.
    """
    pp_dir = Path(eval_root) / bucket / "preprocessed"
    if not pp_dir.is_dir():
        return {"dup_5min": [], "starter_5min": []}

    # First pass: count 5min code occurrences and remember per-uid code.
    codes_5 = Counter()
    uid_to_code5 = {}
    for fn in os.listdir(pp_dir):
        if not fn.endswith(".json"):
            continue
        uid = fn[:-5]
        d = json.load(open(pp_dir / fn))
        snaps = d.get("snapshots") or {}
        s5 = snaps.get("5min") or {}
        c5 = (s5.get("code") or "")
        if not c5.strip():
            continue   # empty/whitespace -> ignore.json's problem, not ours
        uid_to_code5[uid] = c5
        codes_5[c5] += 1

    # Second pass: classify.
    dup = []
    starter = []
    for uid, c5 in uid_to_code5.items():
        if codes_5[c5] >= MIN_DUP_GROUP:
            dup.append(uid)
        if len(c5) < STARTER_LEN_CHARS:
            starter.append(uid)

    return {"dup_5min": sorted(dup), "starter_5min": sorted(starter)}


def compute_all(buckets, eval_root="eval"):
    """Return {bucket: {"dup_5min": [...], "starter_5min": [...]}}."""
    return {b: compute_for_bucket(b, eval_root) for b in buckets}


if __name__ == "__main__":
    import argparse

    BUCKETS = [
        "cip5_khansole", "cip5_quizzlet", "cip5_stonemason",
        "cs109_win26_bayes_irt", "cs109_win26_mutation_clock",
        "cs109_win26_web_md", "cs109_win26_whats_random",
        "falconcode_fa21_education", "falconcode_fa21_popularnames",
        "falconcode_fa21_titanicfares",
    ]

    ap = argparse.ArgumentParser(description=__doc__.strip().split("\n")[0])
    ap.add_argument("--eval-root", default="eval")
    ap.add_argument("--out", default="results/edge_case_uids.json")
    ap.add_argument("--buckets", nargs="+", default=BUCKETS)
    args = ap.parse_args()

    print(f"computing edge-case uids for {len(args.buckets)} buckets...")
    out = compute_all(args.buckets, args.eval_root)

    print(f"\n{'bucket':<32s} {'dup_5min':>10s} {'starter_5min':>14s}")
    print("-" * 60)
    for b in args.buckets:
        d = out[b]
        print(f"{b:<32s} {len(d['dup_5min']):>10d} {len(d['starter_5min']):>14d}")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nwrote {out_path}")
