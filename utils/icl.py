"""
icl.py -- Helpers for in-context-learning methods.

The ICL methods retrieve similar past students from a "support set" bucket
(e.g. cip4_pool for CIP, cs109_<prior_qtr>_pool for CS109) and inject
(similarity_traits + target_snapshot) snippets into the target student's prompt.

This module is pure-Python: no LLM calls, no file writes. It just
loads the pool, scores similarity, and verbalizes match/outcome
strings ready for prompt injection.

Conventions:
  - Activity vector: the order of utils.icl.ACTIVITY_DIMS, z-scored
    against eval/<support_set>/preprocessed/_index.json.
  - "Similar in: ..." string is generated from a small fixed set of
    descriptors so its phrasing is stable / inspectable.

Usage from a method file:

    from utils import icl
    support = student["_support_set"]   # set by generate.py from dataset.json
    pool = icl.load_pool(support)
    matches = icl.find_topk(student, pool, k=2)
    for m in matches:
        traits = m["similarity_traits"]
        snap   = m["target_5min_snippet"]
        ...

Loading the pool is cheap (~1000 small JSONs); we cache it per-support_set
in a module-level dict so repeated method calls in the same Python process
share one read per support set.
"""

import json
import math
import threading
from pathlib import Path

import numpy as np

from utils import datasets as ds


# Activity-vector dimensions, in the order used by build_cip4_pool.py's
# z-score params. If you add a dim there, update here too.
ACTIVITY_DIMS = ["narrative_char_count", "sampled_code_count",
                 "visit_count", "n_unique_assns"]


_POOL_CACHE = {}   # support_set name -> {index, records, uid_to_record}
_POOL_LOCK = threading.Lock()


def load_pool(support_set="cip4_pool"):
    """
    Load a retrieval support set. Returns a dict:
        {
          "index":   <preprocessed/_index.json contents>,
          "records": list of per-student records
                    (only those with target snapshots),
          "uid_to_record": uid -> record,
          "support_set": support_set,
          "dataset_meta": <eval/<support_set>/dataset.json contents or {}>,
        }
    Cached per support_set.

    The original CIP-only API used a hardcoded path. We default to
    "cip4_pool" so existing CIP code paths still work; CS109 and future
    courses pass their own support_set name.
    """
    cached = _POOL_CACHE.get(support_set)
    if cached is not None:
        return cached

    with _POOL_LOCK:
        cached = _POOL_CACHE.get(support_set)
        if cached is not None:
            return cached

        pool_preproc = ds.preprocessed_dir(support_set)
        index_path = pool_preproc / "_index.json"
        if not index_path.exists():
            raise FileNotFoundError(
                f"{index_path} not found. Run the support-set builder for {support_set} first."
            )
        with open(index_path) as f:
            index = json.load(f)

        # Backward compat: CIP4 pool's index keys the target-completers under "khansole_uids".
        # Future support sets should populate "target_uids" with the same semantics.
        target_uids = set(index.get("target_uids") or index.get("khansole_uids") or [])

        records = []
        for fp_path in sorted(pool_preproc.glob("*.json")):
            if fp_path.stem.startswith("_"):
                continue
            if fp_path.stem not in target_uids:
                continue
            with open(fp_path) as fp:
                records.append(json.load(fp))

        # dataset.json supplies cohort_label / target_activity_label used by
        # render_match_block. Optional: fallbacks default to "CIP4" / "khansole"
        # so the cip4_pool produces byte-identical prompt text without ever
        # touching its dataset.json.
        dataset_meta = ds.load_config(support_set) or {}

        cached = {
            "index": index,
            "records": records,
            "uid_to_record": {r["user_id"]: r for r in records},
            "support_set": support_set,
            "dataset_meta": dataset_meta,
        }
        _POOL_CACHE[support_set] = cached
        return cached


def _pool_cohort_label(pool):
    """Short cohort label injected into render_match_block headers.
    Default 'CIP4' preserves byte-identical CIP4 output when the
    pool's dataset.json doesn't set cohort_label."""
    return (pool.get("dataset_meta") or {}).get("cohort_label", "CIP4")


def _pool_target_activity_label(pool):
    """Short label for the target activity, used in the per-horizon
    line ('At 5min on <label>, they had written:'). Defaults to
    'khansole' so CIP4 output is byte-identical."""
    return (pool.get("dataset_meta") or {}).get("target_activity_label", "khansole")


def _pool_activity_dims(pool):
    """Z-score dims for this pool. Falls back to the module ACTIVITY_DIMS
    constant (CIP4 layout) when the pool's index doesn't list them
    explicitly — preserves the pre-CS109 behavior."""
    dims = (pool.get("index") or {}).get("activity_dims")
    return dims if dims else ACTIVITY_DIMS


def _z_vector(record, z_params, dims):
    """Z-scored activity vector in the order of `dims`."""
    out = []
    for d in dims:
        v = float(record.get(d, 0) or 0)
        p = z_params[d]
        out.append((v - p["mean"]) / (p["std"] or 1.0))
    return out


def _euclid(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def find_topk(target_record, pool, k=2):
    """
    Return the k nearest support-set students to `target_record` by Euclidean
    distance on z-scored activity vectors.

    target_record needs whatever dims the pool's index declares in
    `activity_dims`. CIP5 preprocessed records have narrative_char_count,
    sampled_code_count, visit_count; n_unique_assns is computed from
    `unique_assns` if missing. CS109 records carry
    n_unique_questions / sampled_numeric_count directly.
    """
    z_params = pool["index"]["z_params"]
    dims = _pool_activity_dims(pool)

    # Tolerate CIP5 records that didn't materialize n_unique_assns.
    if "n_unique_assns" not in target_record and "unique_assns" in target_record:
        target_record = dict(target_record)
        target_record["n_unique_assns"] = len(target_record["unique_assns"] or [])

    target_vec = _z_vector(target_record, z_params, dims)

    cohort_label = _pool_cohort_label(pool)
    target_label = _pool_target_activity_label(pool)

    scored = []
    for r in pool["records"]:
        d = _euclid(target_vec, _z_vector(r, z_params, dims))
        scored.append((d, r))
    scored.sort(key=lambda x: x[0])

    matches = []
    for dist, r in scored[:k]:
        matches.append({
            "uid": r["user_id"],
            "distance": round(dist, 3),
            "similarity_traits": verbalize_traits(r),
            # Match keys keep the legacy 'khansole_' prefix so the per-student
            # JSON layout (and reporting/compare_viewer.py) stay stable; the
            # value comes from whichever snapshot field the record exposes.
            "khansole_5min_snippet":  _target_snippet(r, "5min"),
            "khansole_10min_snippet": _target_snippet(r, "10min"),
            "khansole_15min_snippet": _target_snippet(r, "15min"),
            "cohort_label": cohort_label,
            "target_activity_label": target_label,
            "record": r,
        })
    return matches


def verbalize_traits(record):
    """One short line describing the student's activity profile.

    CIP records carry n_unique_assns + visit_count; CS109 records carry
    n_unique_questions + n_unique_psets and have no visit_count. We
    dispatch on n_unique_assns presence so CIP output is byte-identical
    to the pre-refactor string."""
    if "n_unique_assns" in record:
        return (
            f"completed {record.get('n_unique_assns', 0)} assignments, "
            f"~{record.get('narrative_char_count', 0):,}-char activity log, "
            f"{record.get('visit_count', 0)} page visits, "
            f"{record.get('sampled_code_count', 0)} code snapshots"
        )
    return (
        f"completed {record.get('n_unique_questions', 0)} questions across "
        f"{record.get('n_unique_psets', 0)} psets, "
        f"~{record.get('narrative_char_count', 0):,}-char activity log, "
        f"{record.get('sampled_code_count', 0)} code snapshots"
    )


def _target_snippet(record, key):
    """Compact 'at N min, this student wrote:' block. Truncated to
    keep prompts short. Reads khansole_snapshots first (CIP4 pool
    records) then falls back to snapshots (CS109 + post-refactor)."""
    snaps = record.get("khansole_snapshots") or record.get("snapshots") or {}
    snap = snaps.get(key)
    if not snap or not snap.get("code"):
        return None
    code = snap["code"]
    # Truncate aggressively -- ICL exemplars should be short.
    if len(code) > 500:
        code = code[:500] + "\n# ... (truncated)"
    return code


def population_stats_blob(support_set="cip4_pool"):
    """The population-stats text precomputed by the support-set builder."""
    pool = load_pool(support_set)
    return pool["index"].get("population_stats_blob", "")


def render_match_block(match, include_horizon="5min", include_summary=False):
    """
    A small Markdown-ish block for one match, ready to inject into a prompt.

    include_horizon:
      - str ("5min" / "10min" / "15min"): single horizon -- legacy default,
        matches what icl_similar.py and icl_similar_with_pop.py expect.
      - tuple/list of horizons: render each one in order. Used by
        icl_similar_summary.py to inject all three snapshots.

    include_summary:
      - True: also render the match's summary (read from match["summary"]).
        Used by icl_similar_summary.py.

    Cohort + target labels come from the match dict (added by find_topk /
    find_topk_by_summary from the support pool's dataset.json). They default
    to "CIP4" / "khansole" so cip4_pool callers get byte-identical text
    without ever touching their dataset.json.
    """
    cohort_label = match.get("cohort_label", "CIP4")
    target_label = match.get("target_activity_label", "khansole")

    if "distance" in match:
        head = f"### Similar past student ({cohort_label}, distance {match['distance']})"
    elif "similarity" in match:
        head = f"### Similar past student ({cohort_label}, similarity {match['similarity']})"
    else:
        head = f"### Similar past student ({cohort_label})"

    out = [head, f"Profile: {match['similarity_traits']}"]

    if include_summary and match.get("summary"):
        out.append("")
        out.append(f"Predicted knowledge state at the time of attempting {target_label}:")
        out.append(match["summary"])

    horizons = (include_horizon,) if isinstance(include_horizon, str) else tuple(include_horizon)
    for h in horizons:
        snap = match.get(f"khansole_{h}_snippet")
        out.append("")
        out.append(f"At {h} on {target_label}, they had written:")
        out.append("```python")
        out.append(snap if snap else "(no snapshot)")
        out.append("```")

    return "\n".join(out)


# ---- Summary-embedding retrieval (for icl_similar_summary / HyDE) -----

# summaries_dir -> {"uids": [...], "summaries": {uid: text},
#                   "matrix": np.ndarray (N, D), "uid_to_record": {uid: record}}
_SUMMARY_CACHE = {}

# Per-summaries_dir lock so concurrent worker threads only build the
# corpus once. Without this, 10 generate.py worker threads each kick
# off a parallel embed of the same 100-doc CIP4 corpus.
_SUMMARY_LOCKS = {}
_SUMMARY_LOCKS_LOCK = threading.Lock()


def _get_summary_lock(summaries_dir):
    with _SUMMARY_LOCKS_LOCK:
        lock = _SUMMARY_LOCKS.get(summaries_dir)
        if lock is None:
            lock = threading.Lock()
            _SUMMARY_LOCKS[summaries_dir] = lock
        return lock


def load_summary_corpus(summaries_dir,
                        support_set="cip4_pool",
                        model="gemini-embedding-2",
                        output_dim=768):
    """
    Load a directory of <uid>.json summary files, embed every summary, and
    build an in-memory retrieval index. Cached per-process and locked so
    only one worker thread does the work; others wait, then read the cache.

    Only includes uids that are also in the support set's pool (i.e. have
    target snapshots), since downstream callers want to inject those snapshots.

    Returns dict with keys: uids, summaries, matrix, uid_to_record.
    """
    from utils import embeddings

    # Fast path: cache already populated.
    if summaries_dir in _SUMMARY_CACHE:
        return _SUMMARY_CACHE[summaries_dir]

    lock = _get_summary_lock(summaries_dir)
    with lock:
        # Double-check: another thread may have populated while we waited.
        if summaries_dir in _SUMMARY_CACHE:
            return _SUMMARY_CACHE[summaries_dir]

        pool = load_pool(support_set)
        uid_to_record = pool["uid_to_record"]

        summaries_path = Path(summaries_dir)
        if not summaries_path.exists():
            raise FileNotFoundError(
                f"{summaries_path} not found. Generate CIP4 summaries first."
            )

        # Prefer the materialized index produced by embed.py. Fall back to
        # walking the summary dir + per-text cache only if the index is
        # missing -- this keeps the method runnable in one shot but logs
        # a clear hint that the explicit step was skipped.
        idx_dir = embeddings.standard_index_dir(summaries_path, model, output_dim)
        idx = embeddings.load_index(idx_dir)

        if idx is not None:
            # Filter to uids that are also in the khansole pool.
            keep = [(i, u) for i, u in enumerate(idx["uids"]) if u in uid_to_record]
            if not keep:
                raise RuntimeError(
                    f"None of the {len(idx['uids'])} indexed uids are in the "
                    f"CIP4 khansole pool. Index path: {idx_dir}"
                )
            kept_indices = [i for i, _ in keep]
            kept_uids = [u for _, u in keep]
            matrix = idx["matrix"][kept_indices]
            summaries_map = {u: idx["summaries"].get(u, "") for u in kept_uids}
        else:
            print(f"  [warn] no materialized index at {idx_dir} -- "
                  f"building corpus on the fly. Run `python embed.py "
                  f"{summaries_path.name} --eval-set {summaries_path.parent.name}` "
                  f"to do this once and persist it.")
            pairs = []
            for f in sorted(summaries_path.glob("*.json")):
                if f.stem in ("manifest", "config", "report"):
                    continue
                try:
                    with open(f) as fp:
                        data = json.load(fp)
                except (json.JSONDecodeError, OSError):
                    continue
                uid = data.get("user_id")
                text = data.get("summary")
                if not uid or not text:
                    continue
                if uid not in uid_to_record:
                    continue   # student isn't in the khansole pool
                pairs.append((uid, text))

            if not pairs:
                raise RuntimeError(
                    f"No usable summaries in {summaries_path} -- empty dir or "
                    f"none of the uids overlap with the CIP4 pool's khansole_uids."
                )

            kept_uids = [p[0] for p in pairs]
            texts = [p[1] for p in pairs]
            matrix = embeddings.embed_many(
                texts, model=model, output_dim=output_dim,
                desc=f"embed:{summaries_path.name}",
            )
            summaries_map = dict(zip(kept_uids, texts))

        _SUMMARY_CACHE[summaries_dir] = {
            "uids": kept_uids,
            "summaries": summaries_map,
            "matrix": matrix,
            "uid_to_record": uid_to_record,
        }
        return _SUMMARY_CACHE[summaries_dir]


def find_topk_by_summary(query_summary, summaries_dir, support_set="cip4_pool", k=2,
                         model="gemini-embedding-2", output_dim=768):
    """
    Top-K past students by cosine similarity in summary-embedding space.

    `query_summary` is the target student's draft summary text (from
    the HyDE base pass). Same return shape as find_topk(), with two
    differences:
      - "similarity" (cosine, higher = closer) instead of "distance"
      - additional "summary" field with the matched student's summary
    """
    from utils import embeddings

    corpus = load_summary_corpus(summaries_dir, support_set=support_set,
                                 model=model, output_dim=output_dim)
    query_vec = embeddings.embed(query_summary, model=model, output_dim=output_dim)

    sims = embeddings.cosine_many(query_vec, corpus["matrix"])
    order = np.argsort(-sims)[:k]

    pool = load_pool(support_set)
    cohort_label = _pool_cohort_label(pool)
    target_label = _pool_target_activity_label(pool)

    matches = []
    for idx in order:
        uid = corpus["uids"][int(idx)]
        record = corpus["uid_to_record"][uid]
        matches.append({
            "uid": uid,
            "similarity": round(float(sims[int(idx)]), 4),
            "similarity_traits": verbalize_traits(record),
            "summary": corpus["summaries"][uid],
            "khansole_5min_snippet":  _target_snippet(record, "5min"),
            "khansole_10min_snippet": _target_snippet(record, "10min"),
            "khansole_15min_snippet": _target_snippet(record, "15min"),
            "cohort_label": cohort_label,
            "target_activity_label": target_label,
            "record": record,
        })
    return matches
