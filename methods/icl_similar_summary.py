"""
icl_similar_summary.py -- HyDE-style two-pass summary generation.

Per target student:
  1. DRAFT  -- generate a base summary with general_v2 (PRO).
  2. EMBED  -- gemini-embedding-2 over the draft (768d).
  3. RETRIEVE -- top-K support-set students by cosine over their general_v2 (PRO)
                 summary embeddings.
  4. REVISE -- re-prompt with narrative + draft + K matches; output the
               final summary.

The REVISE_PROMPT lives per-target under
prompts/icl_similar_summary/icl_similar_summary_<bucket>.py.

Prerequisite (one-time): build the support-set retrieval index BEFORE running
this method:
    python embed.py general_v2 --eval-set <support_bucket>

Caching:
  - Pass 1 hits utils/llm_cache (general_v2 prompt + PRO).
  - Per-summary embedding hits cache/embeddings/<sha>.json.
  - Pass 2 hits utils/llm_cache (revision prompt + PRO).
  Re-running this method with everything unchanged makes zero API calls.
"""

from utils import llm, icl
from utils import datasets as ds
from utils.prompts import load_prompt_module
from methods import general, general_v2


DEFAULT_MODEL = "gemini-3.1-pro-preview"   # revision (pass 2) model
BASE_MODEL    = "gemini-3.1-pro-preview"   # draft (pass 1) model

EMBED_MODEL   = "gemini-embedding-2"
EMBED_DIM     = 768

K_NEIGHBORS   = 2
HORIZONS      = ("5min", "10min", "15min")
INCLUDE_NEIGHBOR_SUMMARY = True

# The summary dir we retrieve over - which method's summaries serve as the corpus.
# cip5_khansole keeps the historical general_v2 corpus for cache continuity; CS109
# uses general because (a) general_v2_cs109.py was deleted on 2026-05-06 in favor
# of general, (b) general's embedding space discriminates better (no shared
# CIP_CONTEXT preamble pulling everything to a centroid). The new cip5
# quizzlet/stonemason buckets get `general` for the same embedding-quality reason
# and because their new cip4 support pools are being built fresh with `general`
# (no general_v2 history to preserve).
SUPPORT_SUMMARY_METHOD_CIP = "general_v2"
SUPPORT_SUMMARY_METHOD_CS109 = "general"
SUPPORT_SUMMARY_METHOD_NEW_CIP = "general"
SUPPORT_SUMMARY_METHOD = SUPPORT_SUMMARY_METHOD_CIP   # default; legacy callers

MAX_SUMMARY_WORDS = 150


def _draft_method_for(bucket):
    """Per-bucket choice of the draft (pass-1) method module. Must match the
    support-pool summary method so query embeddings and support embeddings
    live in the same style/length distribution."""
    if bucket and bucket.startswith("cs109_"):
        return general
    if bucket and bucket.startswith("falconcode_"):
        return general
    if bucket in ("cip5_quizzlet", "cip5_stonemason"):
        return general
    return general_v2


def _support_summary_method_for(bucket):
    if bucket and bucket.startswith("cs109_"):
        return SUPPORT_SUMMARY_METHOD_CS109
    if bucket and bucket.startswith("falconcode_"):
        return SUPPORT_SUMMARY_METHOD_NEW_CIP
    if bucket in ("cip5_quizzlet", "cip5_stonemason"):
        return SUPPORT_SUMMARY_METHOD_NEW_CIP
    return SUPPORT_SUMMARY_METHOD_CIP


def _load_revise_prompt(bucket):
    return load_prompt_module("icl_similar_summary", bucket).REVISE_PROMPT


def generate(student, model):
    return _generate_impl(student, model, k_neighbors=K_NEIGHBORS)


def _generate_impl(student, model, k_neighbors):
    """Shared implementation. Sibling files (e.g. icl_similar_summary_k5)
    call this with their own k_neighbors and re-export everything else."""
    bucket = student["_bucket"]
    draft_method = _draft_method_for(bucket)
    support_summary_method = _support_summary_method_for(bucket)

    # Pass 1: draft summary (per-bucket: general_v2 for CIP, general for CS109).
    draft = draft_method.generate(student, BASE_MODEL)

    # Retrieve K nearest support-set students by cosine over summary embeddings.
    support = student.get("_support_set", "cip4_pool")
    support_summaries_dir = str(ds.summaries_dir(support, support_summary_method))
    matches = icl.find_topk_by_summary(
        draft, support_summaries_dir, support_set=support, k=k_neighbors,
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
        k=k_neighbors,
        matches_block=matches_block,
        max_words=MAX_SUMMARY_WORDS,
    )

    revised = llm.call(prompt, model=model)

    return {
        "summary": revised,
        "draft_summary": draft,
        "k_neighbors": k_neighbors,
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
