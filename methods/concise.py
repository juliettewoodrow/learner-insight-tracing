"""
concise.py -- Like `task_aware`, but asks for a 50-word (rather than 150-word)
summary with explicit instructions to lead with the single most-predictive
misconception.

Hypothesis: a sharper, shorter summary ranks better under logpyx/PMI scoring
because it commits to a specific prediction instead of listing several hedged
guesses.

The PROMPT lives per-target under prompts/concise/concise_<bucket>.py.
"""

from utils import llm
from utils.assignment import KHANSOLE_ASSIGNMENT_BRIEF
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

MAX_SUMMARY_WORDS = 50


def _load_prompt(bucket):
    return load_prompt_module("concise", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    brief = student.get("_assignment_brief") or KHANSOLE_ASSIGNMENT_BRIEF
    prompt = _load_prompt(bucket).format(
        narrative=student["narrative"],
        assignment_brief=brief,
        max_words=MAX_SUMMARY_WORDS,
    )
    return llm.call(prompt, model=model)
