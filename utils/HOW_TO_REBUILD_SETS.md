# How to rebuild `eval/<bucket>/sets/` from raw firebase data

If we delete the three cip5 `eval/<bucket>/sets/` directories (15.4 GB
total) and later need them back — e.g. we change the preprocessing
algorithm and need to re-run `preprocess.py` — this is the recipe.

## Background: the data flow

```
data/code_logs/cip5/*.csv  (~212 GB raw firebase, KEEP)
data/cs109/<quarter>/...   (~20 GB raw firebase, KEEP)
            │
            │   handle_data/cip5/<target>/build_eval.py
            │   handle_data/cs109/build_eval.py
            ▼
eval/<bucket>/sets/<uid>.json    (intermediate; what we want to rebuild)
            │
            │   handle_data/cip5/<target>/preprocess.py
            │   handle_data/cs109/preprocess.py
            ▼
eval/<bucket>/preprocessed/<uid>.json    (KEEP — what every downstream
                                          script actually reads)
```

The `sets/` JSONs contain the raw per-student activity slice
(`prev_week_logs`, raw target-window snapshots, timestamps). They are
the input to `preprocess.py`, which converts them to the narrative +
5/10/15-min snapshot format that everything downstream uses.

**Once you have `preprocessed/<uid>.json` you don't need `sets/` for any
scoring/generation/viewing.** You only need `sets/` if you want to
re-run preprocessing with a new algorithm.

## Rebuild commands

Each cip5 target has its own `build_eval.py`. Their entry points are
self-contained — no argparse for `--bucket`, the bucket is hardcoded
in the file. Run from project root.

### cip5_khansole
```bash
python handle_data/cip5/khansole/build_eval.py
# writes: eval/cip5_khansole/sets/<uid>.json
```

### cip5_quizzlet
```bash
python handle_data/cip5/quizzlet/build_eval.py
# writes: eval/cip5_quizzlet/sets/<uid>.json
```

### cip5_stonemason
```bash
python handle_data/cip5/stonemason/build_eval.py
# writes: eval/cip5_stonemason/sets/<uid>.json
```

Each script walks `data/code_logs/cip5/<uid>.csv` for every CIP5
student, identifies whether they have ≥5 min on the target assignment,
extracts the 7-day pre-target window + target-window snapshots, and
writes one JSON per qualifying student into `eval/<bucket>/sets/`. Took
roughly 5-15 min per cip5 bucket the last time they were run (CPU-only,
no LLM cost).

### cs109 buckets

CS109 build/preprocess is structured slightly differently — see
`handle_data/cs109/build_eval.py` and `handle_data/cs109/preprocess.py`.
Their `sets/` dirs are tiny (~1-3 MB each) so they were not flagged for
deletion.

## After rebuilding sets/

Re-run preprocessing to refresh `preprocessed/`:

```bash
python handle_data/cip5/khansole/preprocess.py    # cip5_khansole
python handle_data/cip5/quizzlet/preprocess.py    # cip5_quizzlet
python handle_data/cip5/stonemason/preprocess.py  # cip5_stonemason
```

Each preprocess script reads `eval/<bucket>/sets/*.json` and writes
`eval/<bucket>/preprocessed/<uid>.json`. Also CPU-only, takes ~5 min
per bucket.

## What can break the rebuild

The only thing that would block rebuilding is if `data/code_logs/cip5/`
itself is gone. We're keeping that 212 GB on disk specifically because
it's the canonical raw source. If it ever needs to be re-downloaded:
see `cip-data-helpers/download_for_students.py` (vendored firebase
downloader).

## Deletion command reference (for the record)

These are the deletion commands that match the recovery recipe above.
They're listed here as documentation of what was deleted, NOT as a
running script.

```bash
rm -rf eval/cip5_khansole/sets/
rm -rf eval/cip5_quizzlet/sets/
rm -rf eval/cip5_stonemason/sets/
```

(cs109 `sets/` dirs are <4 MB each combined and were not deleted.)
