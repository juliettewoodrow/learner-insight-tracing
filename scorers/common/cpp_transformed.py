"""
cpp_transformed.py -- shared score_one for CPP variants with transformed futures.

Mirrors scorers/cpp.py exactly, but the target text (true y) and the K=9
distractor texts come from a TRANSFORM of the student's future work
(precomputed via compute_future.py and stored under
eval/<bucket>/futures/<transform>/<uid>.json), rather than the raw code
snapshot at the target horizon.

Usage from a thin wrapper module (e.g. scorers/cpp_english_desc.py):

    from scorers.common import cpp_english_desc_prompts as prompts_mod
    from scorers.common.cpp_transformed import make_score_one

    DEFAULT_CRITIC = "gemini-3.1-pro-preview"
    SCORING_MODE = "cpp_english_desc"
    SCORE_KEY = "log_p_f_given_s"

    score_one = make_score_one(
        scoring_mode=SCORING_MODE,
        transform_name="english_desc_code",
        prompts_mod=prompts_mod,
    )

Pairing across methods within one scorer run is exact (same seed, same
pool). Approximate pairing with the raw-code CPP run holds when the
available pool of students with a transformed text overlaps the raw-CPP
pool.
"""

import math

from scorers.common import candidates
from scorers.common.pmf import validate_pmf
from utils import llm
from utils.parse_json import parse_json_response


N_DISTRACTORS = 9
# The transforms in futures/ are 5min-anchored only (english_desc_code
# describes the 5min snapshot; future_narrative narrates the first 5 min).
# Multi-horizon scoring would require per-horizon transforms upstream; not
# in scope for v1. Override with score.py --horizons if you've extended the
# upstream transform to multiple horizons.
HORIZONS = ["5min"]
DRAW_IDX = 0
PROB_FLOOR = 1e-8
MAX_OUTPUT_TOKENS = 16384


def _horizon_label(horizon):
    return horizon.replace("min", "")


def _score_one_horizon(record, method, critic, horizon, force_refresh,
                      distractor_pool, prompts_mod):
    """Score one (student, method, horizon). The focal student's
    transformed future text is on record["future_text"]; the distractor
    pool's entries each carry future_text too."""
    truth_text = record.get("future_text")
    if not truth_text:
        return None

    user_id = record["user_id"]
    summary = record["summaries"][method]

    distractors = candidates.sample_distractor_future_texts(
        user_id, distractor_pool,
        n=N_DISTRACTORS, horizon=horizon, draw_idx=DRAW_IDX,
    )
    if not distractors:
        return None

    ordered, true_label = candidates.order_future_candidates(
        user_id, truth_text, distractors, horizon=horizon, draw_idx=DRAW_IDX,
    )

    brief = record.get("_assignment_brief")
    if not brief:
        raise ValueError(
            f"record for {user_id} missing _assignment_brief; "
            f"check eval/{record.get('_bucket')}/dataset.json"
        )

    horizon_label = _horizon_label(horizon)
    prefix = (prompts_mod.CPP_PREFIX
              .replace("{assignment_brief}", brief)
              .replace("{time_horizon}", horizon_label))
    candidate_block = candidates.render_transformed_candidate_block(
        ordered, prompts_mod.CPP_CANDIDATE_TEMPLATE,
    )
    suffix = prompts_mod.CPP_SUFFIX.format(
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

    if isinstance(result, dict) and isinstance(result.get("pmf"), dict):
        pmf = result["pmf"]
        reasoning = str(result.get("reasoning", ""))
    else:
        pmf = result
        reasoning = ""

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


def make_score_one(scoring_mode, transform_name, prompts_mod, default_horizons=None):
    """Return a score_one(record, pool, methods, critic, ...) function bound
    to a specific transform + prompt module.

    default_horizons: per-scorer default; overrides the module-level HORIZONS
    constant. e.g. the 15min variants pass ["15min"] so they don't need a CLI
    --horizons flag to do the right thing. CLI --horizons still overrides if
    passed.
    """
    if default_horizons is None:
        default_horizons = HORIZONS

    def score_one(record, pool, methods, critic, force_refresh=False,
                  horizons=None, distractor_pool=None, **_unused):
        if distractor_pool is None:
            raise ValueError(
                f"{scoring_mode}: distractor_pool is required (must carry "
                f"future_text per student). score.py should build it."
            )

        use_horizons = horizons if horizons else default_horizons
        per_method = {}
        for m in methods:
            horizon_results = {}
            horizons_scored = []
            for h in use_horizons:
                res = _score_one_horizon(
                    record, m, critic, h, force_refresh,
                    distractor_pool=distractor_pool,
                    prompts_mod=prompts_mod,
                )
                horizon_results[h] = res
                if res is not None:
                    horizons_scored.append(h)

            if horizons_scored:
                mean_log_p = sum(
                    horizon_results[h]["log_p_f_given_s"] for h in horizons_scored
                ) / len(horizons_scored)
            else:
                mean_log_p = None

            per_method[m] = {
                "horizons": horizon_results,
                "log_p_f_given_s": mean_log_p,
                "horizons_scored": horizons_scored,
            }

        scored_methods = [m for m in methods if per_method[m]["log_p_f_given_s"] is not None]
        identity_scores = {m: per_method[m]["log_p_f_given_s"] for m in scored_methods}
        identity_ranking = sorted(identity_scores, key=identity_scores.get, reverse=True)

        return {
            "user_id": record["user_id"],
            "critic_model": critic,
            "scoring_mode": scoring_mode,
            "method": scoring_mode,
            "methods_scored": list(methods),
            "n_distractors": N_DISTRACTORS,
            "horizons": list(use_horizons),
            "draw_idx": DRAW_IDX,
            "transform": transform_name,
            "per_method": per_method,
            "identity_scores": identity_scores,
            "identity_ranking": identity_ranking,
            "identity_score_key": "log_p_f_given_s",
        }

    return score_one
