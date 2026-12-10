"""
llm_cache.py — Simple disk cache for LLM calls, keyed by hash(model + prompt).

If the same model and prompt have been seen before, returns the cached response
instead of making an API call. This means you can safely re-run scripts after
changing output directories, limits, etc. without paying for duplicate calls.

Cache lives in: cache/llm_responses/
Each entry is: {sha256_hex}.json
"""

import hashlib
import json
import os
from pathlib import Path

CACHE_DIR = Path("cache/llm_responses")


def _cache_key(model, prompt, nonce=None):
    """
    Hash (model + prompt [+ nonce]) into a cache key.

    `nonce` lets stochastic callers (e.g. high-temperature samples) keep
    separate cache entries for the *same* prompt -- pass nonce=0..N-1
    for N independent samples. Defaults to None for a deterministic key
    that's byte-identical to the legacy scheme.
    """
    payload = {"model": model, "prompt": prompt}
    if nonce is not None:
        payload["nonce"] = nonce
    raw = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def get(model, prompt, nonce=None):
    """Look up a cached response. Returns the response string, or None if not cached.
    If the cache file is corrupt, deletes it and returns None (treat as a miss)."""
    key = _cache_key(model, prompt, nonce)
    path = CACHE_DIR / f"{key}.json"
    if not path.exists():
        return None
    try:
        with open(path) as f:
            entry = json.load(f)
        return entry["response"]
    except (json.JSONDecodeError, KeyError, OSError):
        # Corrupt file — delete it so next put() can recreate cleanly
        try:
            path.unlink()
        except OSError:
            pass
        return None


def delete(model, prompt, nonce=None):
    """Delete the cache entry for (model, prompt[, nonce]) if it exists."""
    key = _cache_key(model, prompt, nonce)
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        try:
            path.unlink()
            return True
        except OSError:
            return False
    return False


def put(model, prompt, response, nonce=None):
    """Store a response in the cache. Atomic: writes to .tmp then renames."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = _cache_key(model, prompt, nonce)
    path = CACHE_DIR / f"{key}.json"
    tmp_path = path.with_suffix(".json.tmp")
    entry = {
        "model": model,
        "prompt": prompt[:200],  # store a prefix for debugging, not the full thing
        "response": response,
    }
    if nonce is not None:
        entry["nonce"] = nonce
    with open(tmp_path, "w") as f:
        json.dump(entry, f, indent=2)
    os.replace(tmp_path, path)
