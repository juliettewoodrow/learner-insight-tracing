"""
icl_calibrated.py -- icl_similar_summary's two-pass HyDE pipeline with
calibrated-claim revise prompt.

Identical to icl_similar_summary in: draft model, support pool resolution,
embedding model, K=2 neighbor retrieval, neighbor render format. The only
difference is the REVISE_PROMPT, which is icl_similar_summary's revise body
extended with claim_calibrated's calibration block (the "list candidate
claims internally / classify each by evidential support / drop unsupported"
machinery). Neighbor summaries are passed in as evidence the calibration
step can cite.

Output shape matches icl_similar_summary: {"summary", "draft_summary",
"k_neighbors", "matches": [...], ...}. Score dirs / viewers / aggregators
read `summary` directly.
"""

from utils import llm, icl
from utils import datasets as ds
from utils.prompts import load_prompt_module
from methods import icl_similar_summary


DEFAULT_MODEL = "gemini-3.1-pro-preview"
BASE_MODEL    = "gemini-3.1-pro-preview"

EMBED_MODEL   = "gemini-embedding-2"
EMBED_DIM     = 768

K_NEIGHBORS   = 2
HORIZONS      = ("5min", "10min", "15min")
INCLUDE_NEIGHBOR_SUMMARY = True


def _load_revise_prompt(bucket):
    return load_prompt_module("icl_calibrated", bucket).REVISE_PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    draft_method = icl_similar_summary._draft_method_for(bucket)
    support_summary_method = icl_similar_summary._support_summary_method_for(bucket)

    # Pass 1: draft (identical to icl_similar_summary's draft so cache hits).
    draft = draft_method.generate(student, BASE_MODEL)

    # Retrieve K=2 nearest support-set students by summary embedding.
    support = student.get("_support_set", "cip4_pool")
    support_summaries_dir = str(ds.summaries_dir(support, support_summary_method))
    matches = icl.find_topk_by_summary(
        draft, support_summaries_dir, support_set=support, k=K_NEIGHBORS,
        model=EMBED_MODEL, output_dim=EMBED_DIM,
    )

    matches_block = "\n\n".join(
        icl.render_match_block(m,
                               include_horizon=HORIZONS,
                               include_summary=INCLUDE_NEIGHBOR_SUMMARY)
        for m in matches
    )

    prompt = _load_revise_prompt(bucket).format(
        narrative=student["narrative"],
        draft_summary=draft,
        k=K_NEIGHBORS,
        matches_block=matches_block,
    )

    revised = llm.call(prompt, model=model)

    return {
        "summary": revised,
        "draft_summary": draft,
        "k_neighbors": K_NEIGHBORS,
        "horizons": list(HORIZONS),
        "include_neighbor_summary": INCLUDE_NEIGHBOR_SUMMARY,
        "embed_model": EMBED_MODEL,
        "embed_dim": EMBED_DIM,
        "support_set": support,
        "support_summaries_dir": support_summaries_dir,
        "matches": [
            {
                "uid": m["uid"],
                "similarity": m["similarity"],
                "similarity_traits": m["similarity_traits"],
                "summary": m["summary"],
                "khansole_5min_snippet":  m.get("khansole_5min_snippet"),
                "khansole_10min_snippet": m.get("khansole_10min_snippet"),
                "khansole_15min_snippet": m.get("khansole_15min_snippet"),
            }
            for m in matches
        ],
    }
