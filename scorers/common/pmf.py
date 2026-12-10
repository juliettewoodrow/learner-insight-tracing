"""
pmf.py -- validation helpers for LLM-returned probability mass functions.

Invalid PMFs raise ValueError so score.py can retry with force_refresh=True
(which deletes the cached bad LLM response and re-queries). A true-label
probability of exactly 0 is allowed when the PMF is otherwise valid; callers
should floor only for log() computation, not for storage.

Strict on shape: every expected label must be present, no extra keys, every
value numeric and in [0, 1], sum within tol of 1.0.
"""

import math


def validate_pmf(pmf, expected_labels, tol=1e-2):
    """
    Validate and lightly clean an LLM-returned PMF.

    pmf: dict from the parsed LLM response.
    expected_labels: iterable of the keys we require (candidate letters + "OTHER").
    tol: how far the sum is allowed to deviate from 1.0.

    Returns (cleaned_pmf, pmf_sum). Raises ValueError on any malformed input,
    so score.py's existing 3-attempt retry catches it and refreshes the cache.
    """
    if not isinstance(pmf, dict) or not pmf:
        raise ValueError("PMF is empty or not a JSON object")

    expected = list(expected_labels)
    expected_set = set(expected)
    got_set = set(pmf.keys())

    missing = [label for label in expected if label not in pmf]
    if missing:
        raise ValueError(f"PMF missing required keys: {missing}")

    extra = sorted(got_set - expected_set)
    if extra:
        raise ValueError(f"PMF has unexpected keys: {extra}")

    cleaned = {}
    for label in expected:
        raw = pmf[label]
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"PMF value for {label} is not numeric: {raw!r}")

        if not math.isfinite(value):
            raise ValueError(f"PMF value for {label} is not finite: {value}")
        if value < 0 or value > 1:
            raise ValueError(f"PMF value for {label} is not a probability: {value}")

        cleaned[label] = value

    pmf_sum = sum(cleaned.values())
    if abs(pmf_sum - 1.0) > tol:
        raise ValueError(f"PMF sums to {pmf_sum:.6f}, outside tolerance {tol}")

    return cleaned, pmf_sum
