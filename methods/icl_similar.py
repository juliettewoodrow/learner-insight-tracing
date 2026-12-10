"""
icl_similar.py -- Few-shot ICL from K=2 most-similar past students.

For each target student we:
  1. Look up the 2 nearest support-set students by Euclidean distance on a
     z-scored activity vector (utils.icl.ACTIVITY_DIMS).
  2. For each match, inject a short block: profile traits + their actual
     target snapshot (truncated).
  3. Ask the model to summarize the target.

The PROMPT lives per-target under prompts/icl_similar/icl_similar_<bucket>.py.
"""

from utils import llm, icl
from utils.assignment import KHANSOLE_ASSIGNMENT_BRIEF
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

# ---- knobs -------------------------------------------------------------
SIMILARITY_METHOD = "zscore_euclidean(narrative_char_count, sampled_code_count, visit_count, n_unique_assns)"
K_NEIGHBORS       = 2
HORIZON           = "5min"
POPULATION_STATS  = None        # icl_similar = examples only
MAX_SUMMARY_WORDS = 150


def _load_prompt(bucket):
    return load_prompt_module("icl_similar", bucket).PROMPT


def _build_matches_block(matches):
    return "\n\n".join(icl.render_match_block(m, include_horizon=HORIZON)
                       for m in matches)


def generate(student, model):
    bucket = student["_bucket"]
    support = student.get("_support_set", "cip4_pool")
    brief   = student.get("_assignment_brief") or KHANSOLE_ASSIGNMENT_BRIEF
    pool = icl.load_pool(support)
    matches = icl.find_topk(student, pool, k=K_NEIGHBORS)
    matches_block = _build_matches_block(matches)
    prompt = _load_prompt(bucket).format(
        narrative=student["narrative"],
        assignment_brief=brief,
        k=K_NEIGHBORS,
        matches_block=matches_block,
        max_words=MAX_SUMMARY_WORDS,
    )
    return llm.call(prompt, model=model)
