"""
cpp.py -- Contrastive Predictive Probability (CPP).

Inverts pmi_same / logpyx_same: condition on the TBKS, ask which of the
candidate FUTURE CODE snapshots is the student's actual continuation.

For each student i, method m, horizon h in {5min, 10min, 15min}:

    candidates C_i = {F_i, F_{j_1}, ..., F_{j_K}, OTHER}

where F_i is the true snapshot at horizon h and the F_{j_*} are real
snapshots from other students working on the same assignment at the
same horizon. The evaluator is given the TBKS S_i^m + the assignment
brief + C_i and returns a PMF over C_i. The CPP score is

    CPP(S_i^m, F_i, h) = log P_hat(F_i | S_i^m, C_i)

OTHER absorbs open-vocabulary residual mass so the recovered probability
approximates open-vocabulary P(F_i | S_i^m), not its renormalization
onto the listed candidates.

PAIRING. Distractor candidate STUDENTS and their order are seeded by
(user_id, horizon, draw_idx) only -- method-independent -- so every method
sees the same C_i for the same (student, horizon). This makes per-method
comparisons paired across methods (a method gets harder distractors only
if every other method does too).

INDEPENDENCE ACROSS HORIZONS. The seed includes the horizon, so the 5/10/15-min
candidate sets are independently sampled. This keeps the temporal-decay
story interpretable.

DRAWS. draw_idx=0 in v1 (single draw). The seed includes draw_idx for a
forward-compatible M-draws stability run.

SCORE_KEY: per_method[m]["log_p_f_given_s"] is the across-horizon mean
(of horizons that succeeded for this student). identity_scores ranks
methods by this scalar.

PER-STUDENT OUTPUT shape:
    per_method[m] = {
        "horizons": {
            "5min":  {log_p_f_given_s, p_f_given_s_raw, p_other, pmf, ...} or None,
            "10min": ...,
            "15min": ...,
        },
        "log_p_f_given_s": float,           # mean across horizons that succeeded
        "horizons_scored": ["5min", "10min", "15min"],
    }

Constant methods (like `bad`) need no special case here -- a constant
TBKS contains no student-specific information, so the LLM has no signal
to identify the true future and the PMF collapses toward uniform; the
resulting log P is correctly low.
"""

import math

from scorers.common import candidates
from scorers.common import cpp_prompts
from scorers.common.pmf import validate_pmf
from utils import llm
from utils.parse_json import parse_json_response


DEFAULT_CRITIC = "gemini-3.1-pro-preview"
SCORING_MODE = "cpp"
SCORE_KEY = "log_p_f_given_s"

N_DISTRACTORS = 9                 # K: 9 distractors + 1 true + OTHER -> 11-key PMF
HORIZONS = ["5min", "10min", "15min"]
DRAW_IDX = 0                      # v1: single draw; M-draw extension wires this up
PROB_FLOOR = 1e-8

# Gemini Pro 3.1 thinking + output share the output budget. With K=9 + OTHER
# the PMF response itself is tiny, but ~3k thinking + the JSON needs headroom.
MAX_OUTPUT_TOKENS = 16384


def _horizon_label(horizon):
    """`5min` -> `5`, `10min` -> `10`, `15min` -> `15`."""
    return horizon.replace("min", "")


def _score_one_horizon(record, pool, method, critic, horizon, force_refresh,
                       distractor_pool=None):
    """
    Score one (student, method, horizon). Returns the per-horizon dict
    or None if this student has no snapshot at this horizon.

    distractor_pool: optional preprocessed-only pool used SOLELY for sampling
    distractor future-code snapshots. CPP distractors only need
    snapshots[horizon].code -- summaries are irrelevant -- so callers (score.py)
    pass the full eligible set here, decoupling distractor coverage from
    "which students have summaries on disk". This keeps distractor draws
    stable across summary-coverage expansions (e.g. scoring the first 100
    of validation_300 today and the rest later hits the cache). Falls back
    to `pool` if not provided (backward compat).
    """
    snap = (record.get("snapshots") or {}).get(horizon)
    if not snap:
        return None
    y_true = snap.get("code", "")
    if not y_true:
        return None

    user_id = record["user_id"]
    summary = record["summaries"][method]

    distractors = candidates.sample_distractor_futures(
        user_id, distractor_pool if distractor_pool is not None else pool,
        n=N_DISTRACTORS, horizon=horizon, draw_idx=DRAW_IDX,
    )
    if not distractors:
        return None  # nothing to compare against

    ordered, true_label = candidates.order_future_candidates(
        user_id, y_true, distractors, horizon=horizon, draw_idx=DRAW_IDX,
    )

    # Bucket dispatch happens via record["_assignment_brief"] (populated by
    # load_pool from the bucket's dataset.json). The prompt itself is course-
    # agnostic.
    brief = record.get("_assignment_brief")
    if not brief:
        raise ValueError(
            f"record for {user_id} missing _assignment_brief; "
            f"check eval/{record.get('_bucket')}/dataset.json"
        )
    # str.replace, not str.format -- the prompt contains a literal example PMF
    # like {"A": 0.04, ...} that .format would interpret as a placeholder.
    horizon_label = _horizon_label(horizon)
    prefix = (cpp_prompts.CPP_PREFIX
              .replace("{assignment_brief}", brief)
              .replace("{time_horizon}", horizon_label))
    candidate_block = candidates.render_future_candidate_block(
        ordered, cpp_prompts.CPP_CANDIDATE_TEMPLATE,
    )
    suffix = cpp_prompts.CPP_SUFFIX.format(
        summary=summary,
        snapshot_minutes=horizon_label,
        candidate_block=candidate_block,
    )
    raw = llm.call_with_prefix(
        prefix, suffix,
        model=critic, force_refresh=force_refresh,
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )
    result = parse_json_response(raw)

    # Tolerate either {"reasoning": ..., "pmf": {...}} (new schema) or a bare
    # PMF dict (legacy / cached older responses).
    if isinstance(result, dict) and isinstance(result.get("pmf"), dict):
        pmf = result["pmf"]
        reasoning = str(result.get("reasoning", ""))
    else:
        pmf = result
        reasoning = ""

    # Strict validation: missing/extra keys, non-numeric values, or sum
    # outside tolerance raise ValueError, which score.py's retry loop
    # catches and re-attempts with force_refresh=True (cache purged).
    expected_labels = [label for label, *_ in ordered] + ["OTHER"]
    pmf, pmf_sum = validate_pmf(pmf, expected_labels)

    p_raw = pmf[true_label]
    p_floored = max(p_raw, PROB_FLOOR)

    return {
        "log_p_f_given_s": math.log(p_floored),
        "p_f_given_s_raw": p_raw,
        "p_f_given_s_floored": p_floored,
        "p_other": pmf["OTHER"],
        "pmf_sum": pmf_sum,
        "pmf": pmf,
        "reasoning": reasoning,
        "true_candidate_label": true_label,
        "n_candidates": len(ordered),
        "candidate_order": [
            {"label": lab, "is_true": tru, "source_uid": src, "horizon": h}
            for lab, _, tru, src, h in ordered
        ],
    }


def score_one(record, pool, methods, critic, force_refresh=False, horizons=None,
              distractor_pool=None, **_unused):
    """
    Score one student across `methods` over the given horizons (default: all).

    `horizons` may be passed as a list (e.g. ["5min"]) to restrict scoring
    to a single horizon. None / unset means use all of HORIZONS.

    `distractor_pool`: see _score_one_horizon. Decouples distractor coverage
    from summary coverage; pass the full eligible preprocessed pool here.
    """
    use_horizons = horizons if horizons else HORIZONS
    per_method = {}
    for m in methods:
        horizon_results = {}
        horizons_scored = []
        for h in use_horizons:
            res = _score_one_horizon(record, pool, m, critic, h, force_refresh,
                                     distractor_pool=distractor_pool)
            horizon_results[h] = res
            if res is not None:
                horizons_scored.append(h)

        # Across-horizon mean of log P(F|S). Methods are ranked on this scalar.
        # None (not floor) when no requested horizon was scoreable for this
        # student -- snapshot availability is method-independent, so this
        # signals "no data" rather than "LLM gave 0 probability". Downstream
        # readers must skip None records.
        if horizons_scored:
            mean_log_p = sum(horizon_results[h]["log_p_f_given_s"] for h in horizons_scored) / len(horizons_scored)
        else:
            mean_log_p = None

        per_method[m] = {
            "horizons": horizon_results,
            "log_p_f_given_s": mean_log_p,
            "horizons_scored": horizons_scored,
        }

    # Identity ranking restricted to methods with actual data. When no method
    # has any scored horizon (the all-None case), both fields are empty.
    scored_methods = [m for m in methods if per_method[m][SCORE_KEY] is not None]
    identity_scores = {m: per_method[m][SCORE_KEY] for m in scored_methods}
    identity_ranking = sorted(identity_scores, key=identity_scores.get, reverse=True)

    return {
        "user_id": record["user_id"],
        "critic_model": critic,
        "scoring_mode": SCORING_MODE,
        "method": "promptnce_cpp",
        "methods_scored": list(methods),
        "n_distractors": N_DISTRACTORS,
        "horizons": list(use_horizons),
        "draw_idx": DRAW_IDX,
        "per_method": per_method,
        "identity_scores": identity_scores,
        "identity_ranking": identity_ranking,
        "identity_score_key": SCORE_KEY,
    }
