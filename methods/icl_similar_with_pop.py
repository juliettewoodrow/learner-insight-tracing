"""
icl_similar_with_pop.py -- Few-shot ICL with both nearest neighbors AND
                           population stats injected into the prompt.

Same retrieval as icl_similar.py (K=2 z-scored Euclidean nearest support-set
students, with their target 5-min snapshot), plus a small precomputed
population-stats blob from the support pool's _index.json.

The PROMPT lives per-target under
prompts/icl_similar_with_pop/icl_similar_with_pop_<bucket>.py.
"""

from utils import llm, icl
from utils.assignment import KHANSOLE_ASSIGNMENT_BRIEF
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

SIMILARITY_METHOD = "zscore_euclidean(narrative_char_count, sampled_code_count, visit_count, n_unique_assns)"
K_NEIGHBORS       = 2
HORIZON           = "5min"
POPULATION_STATS  = "<support_pool>/_index.json::population_stats_blob"
MAX_SUMMARY_WORDS = 150


def _load_prompt(bucket):
    return load_prompt_module("icl_similar_with_pop", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    support = student.get("_support_set", "cip4_pool")
    brief   = student.get("_assignment_brief") or KHANSOLE_ASSIGNMENT_BRIEF
    pool = icl.load_pool(support)
    matches = icl.find_topk(student, pool, k=K_NEIGHBORS)
    matches_block = "\n\n".join(
        icl.render_match_block(m, include_horizon=HORIZON) for m in matches
    )
    prompt = _load_prompt(bucket).format(
        narrative=student["narrative"],
        assignment_brief=brief,
        population_stats=icl.population_stats_blob(support),
        k=K_NEIGHBORS,
        matches_block=matches_block,
        max_words=MAX_SUMMARY_WORDS,
    )
    return llm.call(prompt, model=model)
