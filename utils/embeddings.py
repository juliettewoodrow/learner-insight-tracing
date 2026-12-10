"""
embeddings.py -- Thin Gemini-embedding client with disk + in-memory cache.

Same caching philosophy as utils/llm_cache.py: the key is
sha256(model + text + output_dim); entries live under cache/embeddings/.
A module-level dict memoizes hits within one process so repeated
queries are O(1).

Public surface:
    embed(text)                    -> np.ndarray, shape (D,)
    embed_many(texts, desc=...)    -> np.ndarray, shape (N, D)
    cosine(a, b)                   -> float
    cosine_many(query_vec, matrix) -> np.ndarray of length N

NOT supported: chunking. If the input exceeds the model's input cap,
the API will raise -- handle upstream. For 150-word summaries this
is a non-issue (gemini-embedding-002 is 8192 tokens).
"""

import hashlib
import json
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import numpy as np
from tqdm import tqdm

from utils.llm import _with_retry
from utils.token_tracker import tracker


DEFAULT_MODEL = "gemini-embedding-2"
DEFAULT_DIM   = 768

CACHE_DIR = Path("cache/embeddings")

# Per-process memoization on top of the disk cache. Key is the same
# sha256 used on disk, so repeat calls in one Python process avoid
# even the json.load.
_MEM = {}


# ---- cache layer -------------------------------------------------------

def _cache_key(model, text, output_dim):
    payload = {"model": model, "text": text, "dim": output_dim}
    raw = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def _cache_get(model, text, output_dim):
    key = _cache_key(model, text, output_dim)
    if key in _MEM:
        return _MEM[key]
    path = CACHE_DIR / f"{key}.json"
    if not path.exists():
        return None
    try:
        with open(path) as f:
            entry = json.load(f)
        vec = np.array(entry["vector"], dtype=np.float32)
        _MEM[key] = vec
        return vec
    except (json.JSONDecodeError, KeyError, OSError):
        try:
            path.unlink()
        except OSError:
            pass
        return None


def _cache_put(model, text, output_dim, vec):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = _cache_key(model, text, output_dim)
    path = CACHE_DIR / f"{key}.json"
    # Unique tmp filename per call -- two threads writing the SAME embedding
    # (e.g. the same CIP4 summary embedded by parallel worker threads) won't
    # collide on the .tmp file. os.replace is still atomic at the dest.
    tmp_path = path.with_name(f"{key}.json.tmp.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex[:8]}")
    entry = {
        "model": model,
        "text_prefix": text[:200],
        "dim": output_dim,
        "vector": vec.tolist(),
    }
    try:
        with open(tmp_path, "w") as f:
            json.dump(entry, f)
        os.replace(tmp_path, path)
    finally:
        # If os.replace raced and our tmp is left behind, clean it up.
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    _MEM[key] = vec


# ---- API call ----------------------------------------------------------

def _api_embed(text, model, output_dim):
    """One API call, no caching. Tracks tokens for cost reporting."""
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = _with_retry(lambda: client.models.embed_content(
        model=model,
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=output_dim),
    ))
    usage = getattr(response, "usage_metadata", None)
    if usage is not None:
        tracker.add(input_tokens=getattr(usage, "prompt_token_count", 0) or 0,
                    output_tokens=0)
    # response.embeddings is a list of ContentEmbedding; we sent one input.
    vec = np.array(response.embeddings[0].values, dtype=np.float32)
    return vec


# ---- public API --------------------------------------------------------

def embed(text, model=DEFAULT_MODEL, output_dim=DEFAULT_DIM):
    """Return a numpy float32 vector of shape (output_dim,). Cached."""
    cached = _cache_get(model, text, output_dim)
    if cached is not None:
        tracker.add_cache_hit()
        return cached
    vec = _api_embed(text, model, output_dim)
    _cache_put(model, text, output_dim, vec)
    return vec


def embed_many(texts, model=DEFAULT_MODEL, output_dim=DEFAULT_DIM,
               desc=None, max_workers=10):
    """
    Embed each text in parallel. Returns a numpy matrix (N, output_dim).
    Returned rows match the order of `texts`. Cache hits are free.
    """
    out = [None] * len(texts)

    def worker(i):
        out[i] = embed(texts[i], model=model, output_dim=output_dim)

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = [ex.submit(worker, i) for i in range(len(texts))]
        iterator = as_completed(futures)
        if desc:
            iterator = tqdm(iterator, total=len(futures), desc=desc)
        for f in iterator:
            f.result()  # surface exceptions

    return np.stack(out)


def cosine(a, b):
    """Cosine similarity between two 1D vectors."""
    na = float(np.linalg.norm(a)) + 1e-12
    nb = float(np.linalg.norm(b)) + 1e-12
    return float(np.dot(a, b) / (na * nb))


def cosine_many(query_vec, matrix):
    """
    Cosine similarity between a query vector (D,) and each row of
    `matrix` (N, D). Returns 1D array of length N.
    """
    nq = float(np.linalg.norm(query_vec)) + 1e-12
    nm = np.linalg.norm(matrix, axis=1) + 1e-12
    return (matrix @ query_vec) / (nm * nq)


# ---- Materialized corpus index (eager build) ---------------------------
#
# The per-text cache (cache/embeddings/<sha>.json) prevents re-API-calling
# the same text. A materialized index is one level up: a stable artifact
# at eval/embeddings/<bucket>/<method>__<slug>__<dim>d/ that names the
# corpus and freezes the (uids, matrix) pair so retrieval-time loading is
# fast + transparent. Built once via embed.py; read by find_topk_by_summary.

def standard_index_dir(summaries_dir, model=DEFAULT_MODEL, output_dim=DEFAULT_DIM):
    """
    Conventional path for the materialized index of a summaries dir, in the
    bucket-first layout:

    eval/<bucket>/summaries/<method>/  ->  eval/<bucket>/embeddings/<method>__<model>__<dim>d/
    """
    p = Path(summaries_dir).resolve()
    method = p.name
    # The summaries dir's grandparent is the bucket dir (eval/<bucket>/summaries/<method>).
    bucket_dir = p.parent.parent
    slug = model.replace("/", "_")
    return bucket_dir / "embeddings" / f"{method}__{slug}__{output_dim}d"


def materialize_index(summaries_dir, output_dir=None,
                      model=DEFAULT_MODEL, output_dim=DEFAULT_DIM):
    """
    Walk a directory of <uid>.json summary files, embed each summary
    (per-text cache layer makes this free on re-run), and write a
    materialized index to output_dir.

    Output:
        output_dir/uids.json     -- list of uids in matrix-row order
        output_dir/matrix.npy    -- (N, output_dim) float32
        output_dir/manifest.json -- {model, dim, n, summaries_dir, ts}

    Returns dict with uids, summaries (dict), matrix, output_dir.
    """
    summaries_path = Path(summaries_dir)
    if not summaries_path.exists():
        raise FileNotFoundError(f"{summaries_path} does not exist")

    if output_dir is None:
        output_dir = standard_index_dir(summaries_path, model, output_dim)
    output_dir = Path(output_dir)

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
        if uid and text:
            pairs.append((uid, text))

    if not pairs:
        raise RuntimeError(f"No usable summaries in {summaries_path}")

    uids = [p[0] for p in pairs]
    texts = [p[1] for p in pairs]
    matrix = embed_many(texts, model=model, output_dim=output_dim,
                         desc=f"embed:{summaries_path.name}")

    output_dir.mkdir(parents=True, exist_ok=True)
    np.save(output_dir / "matrix.npy", matrix)
    with open(output_dir / "uids.json", "w") as f:
        json.dump(uids, f, indent=2)
    with open(output_dir / "manifest.json", "w") as f:
        json.dump({
            "kind": "summary_embeddings",
            "model": model,
            "dim": output_dim,
            "n": len(uids),
            "summaries_dir": str(summaries_path),
            "built_ts": datetime.now().isoformat(timespec="seconds"),
        }, f, indent=2)

    return {
        "uids": uids,
        "summaries": dict(zip(uids, texts)),
        "matrix": matrix,
        "output_dir": output_dir,
    }


def load_index(output_dir):
    """
    Inverse of materialize_index. Returns dict with uids, summaries
    (read fresh from manifest's summaries_dir), matrix, manifest -- or
    None if the index dir is missing or incomplete.
    """
    output_dir = Path(output_dir)
    matrix_path = output_dir / "matrix.npy"
    uids_path = output_dir / "uids.json"
    manifest_path = output_dir / "manifest.json"
    if not (matrix_path.exists() and uids_path.exists() and manifest_path.exists()):
        return None

    matrix = np.load(matrix_path)
    with open(uids_path) as f:
        uids = json.load(f)
    with open(manifest_path) as f:
        manifest = json.load(f)

    summaries = {}
    summaries_dir = Path(manifest["summaries_dir"])
    for uid in uids:
        sp = summaries_dir / f"{uid}.json"
        if not sp.exists():
            continue
        try:
            with open(sp) as fp:
                summaries[uid] = json.load(fp).get("summary", "")
        except (json.JSONDecodeError, OSError):
            pass

    return {
        "uids": uids,
        "summaries": summaries,
        "matrix": matrix,
        "manifest": manifest,
    }
