"""
utils/datasets.py - dataset config + path construction for the bucket-first eval/ layout.

Each eval bucket is a self-contained dir under eval/<bucket>/ with:
  dataset.json                    config: course, target_q_id, support_set, splits, ...
  uids/                           train_50.json, validation_300.json, test.json, ...
  sets/                           raw per-student records (one .json per uid)
  preprocessed/                   narratives + 5/10/15-min target snapshots
  summaries/<method>/<uid>.json   one per (method, uid)
  scores/<scorer>/<uid>.json      flat per-uid for "joint" scorers
  scores/<scorer>/<method>/<uid>.json   per-method subdir for "same" scorers
  embeddings/<method>__<slug>__<dim>d/  retrieval indexes (mostly support buckets)

dataset.json schema (informal):
  {
    "version": 1,
    "course":              "cip" | "cs109",
    "course_label":        free text,
    "kind":                "eval" | "support",
    "target_q_id":         the assignment id we predict snapshots on (eval only),
    "support_set":         the bucket name to use for ICL retrieval (eval only),
    "lookback_days":       7,
    "snapshot_horizons_min": [5, 10, 15],
    "splits": {            (eval only) logical name -> uid file basename in uids/
        "train":      "train_50",
        "validation": "validation_300",
        "test":       "test"
    },
    "course_context_ref":   "module.path:CONSTANT_NAME",  # injected into method prompts
    "assignment_brief_ref": "module.path:CONSTANT_NAME"   # injected into scorer + brief-using method prompts
  }

Why a registry-of-refs instead of inlining the brief text into dataset.json?
  - The briefs are long (1-2 KB of prose) and live happily as Python module
    constants. Storing the string twice (in code AND in JSON) drifts. The ref
    points to the source of truth.
  - The course context block is the same story.
"""

import importlib
import json
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent.parent / "eval"


# --------------- path helpers ---------------

def bucket_root(bucket):
    return EVAL_ROOT / bucket


def dataset_json_path(bucket):
    return bucket_root(bucket) / "dataset.json"


def sets_dir(bucket):
    return bucket_root(bucket) / "sets"


def preprocessed_dir(bucket):
    return bucket_root(bucket) / "preprocessed"


def summaries_dir(bucket, method=None):
    base = bucket_root(bucket) / "summaries"
    return base / method if method else base


def scores_dir(bucket, scorer=None, subdir=None):
    """scorer = name of the scorer; subdir = optional grouping (e.g. critic-model slug)."""
    base = bucket_root(bucket) / "scores"
    if subdir:
        base = base / subdir
    return base / scorer if scorer else base


def embeddings_dir(bucket, name=None):
    base = bucket_root(bucket) / "embeddings"
    return base / name if name else base


def futures_dir(bucket, transform=None):
    """Per-bucket dir for target-side transforms (futures/) used by
    CPP-variant scorers. eval/<bucket>/futures/<transform>/<uid>.json."""
    base = bucket_root(bucket) / "futures"
    return base / transform if transform else base


def uids_dir(bucket):
    return bucket_root(bucket) / "uids"


# --------------- config loading ---------------

def load_config(bucket):
    """Read eval/<bucket>/dataset.json. Returns None if file is missing
    (call sites can fall back to defaults / fail loudly as they prefer)."""
    p = dataset_json_path(bucket)
    if not p.exists():
        return None
    with open(p) as f:
        return json.load(f)


def _resolve_ref(ref):
    """Resolve a "module.path:NAME" string to the actual attribute. Returns None on falsy ref."""
    if not ref:
        return None
    if ":" not in ref:
        raise ValueError(f"Bad ref {ref!r}: expected 'module.path:CONSTANT_NAME'")
    mod_path, attr = ref.split(":", 1)
    mod = importlib.import_module(mod_path)
    return getattr(mod, attr)


def get_brief(bucket):
    """Resolve the assignment brief text for this bucket via dataset.json's assignment_brief_ref."""
    cfg = load_config(bucket)
    if not cfg:
        return None
    ref = cfg.get("assignment_brief_ref")
    brief = _resolve_ref(ref)
    if ref and brief is None:
        raise RuntimeError(
            f"Assignment brief {ref} is empty. The FalconCode problem statements are "
            "not redistributed; see the docstring of that module for how to fill it in "
            "from your own copy of FalconCode.")
    return brief


def get_context(bucket):
    """Resolve the course-context block for this bucket via dataset.json's course_context_ref."""
    cfg = load_config(bucket)
    if not cfg:
        return None
    return _resolve_ref(cfg.get("course_context_ref"))


def get_support_set(bucket):
    """Return the support-bucket name for this eval bucket (e.g. 'cip4_pool'), or None."""
    cfg = load_config(bucket)
    return cfg.get("support_set") if cfg else None


# --------------- splits / uid lists ---------------

def resolve_split_filename(bucket, split):
    """Map a logical split name ('train' / 'validation' / 'test') to a uid file basename
    via dataset.json's splits map. If `split` is already a file basename
    (e.g. 'validation_300'), pass it through unchanged."""
    cfg = load_config(bucket) or {}
    splits = cfg.get("splits", {})
    return splits.get(split, split)


def load_uids(bucket, split):
    """Load a uid list. `split` may be a logical name from dataset.json's splits map
    (e.g. 'validation') or a file basename in uids/ (e.g. 'validation_300')."""
    name = resolve_split_filename(bucket, split)
    p = uids_dir(bucket) / f"{name}.json"
    if not p.exists():
        raise FileNotFoundError(
            f"No uid file at {p}. Tried split={split!r} -> {name!r}.json. "
            f"Available: {sorted(f.name for f in uids_dir(bucket).glob('*.json'))}"
        )
    with open(p) as f:
        return json.load(f)


# --------------- bucket discovery ---------------

def discover_buckets(kind=None):
    """List bucket names under eval/ that have a dataset.json. Optionally filter by kind."""
    out = []
    if not EVAL_ROOT.exists():
        return out
    for d in sorted(EVAL_ROOT.iterdir()):
        if not d.is_dir():
            continue
        cfg_path = d / "dataset.json"
        if not cfg_path.exists():
            continue
        if kind is None:
            out.append(d.name)
        else:
            try:
                with open(cfg_path) as f:
                    cfg = json.load(f)
                if cfg.get("kind") == kind:
                    out.append(d.name)
            except (json.JSONDecodeError, OSError):
                continue
    return out


def auto_detect_eval_bucket():
    """If exactly one eval bucket exists under eval/, return its name. Else raise."""
    candidates = discover_buckets(kind="eval")
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise RuntimeError("No eval buckets found under eval/ with kind='eval' in dataset.json.")
    raise RuntimeError(
        f"Multiple eval buckets found ({candidates}); pass --bucket explicitly."
    )
