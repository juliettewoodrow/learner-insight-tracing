"""
icl_population_only.py -- ICL with population stats only (no example students).

Drops the precomputed population-stats blob into the prompt as the only
form of "what's typical for this cohort". No nearest-neighbor retrieval.

The PROMPT lives per-target under
prompts/icl_population_only/icl_population_only_<bucket>.py.
"""

from utils import llm, icl
from utils.assignment import KHANSOLE_ASSIGNMENT_BRIEF
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

SIMILARITY_METHOD = None
K_NEIGHBORS       = 0
POPULATION_STATS  = "<support_pool>/_index.json::population_stats_blob"
MAX_SUMMARY_WORDS = 150


def _load_prompt(bucket):
    return load_prompt_module("icl_population_only", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    support = student.get("_support_set", "cip4_pool")
    brief   = student.get("_assignment_brief") or KHANSOLE_ASSIGNMENT_BRIEF
    prompt = _load_prompt(bucket).format(
        narrative=student["narrative"],
        assignment_brief=brief,
        population_stats=icl.population_stats_blob(support),
        max_words=MAX_SUMMARY_WORDS,
    )
    return llm.call(prompt, model=model)
