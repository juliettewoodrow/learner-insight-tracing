"""
general.py -- LLM summary of the student's 7-day activity, no task info.

Sends the student's narrative to the model and asks for a concise
knowledge-state summary (misconceptions, successes, likely mistakes).

The PROMPT string lives under prompts/general/general_<bucket>.py with a
course-shared fallback (prompts/general/general_<course>.py). All cs109_*
buckets fall back to general_cs109.py; cip5_khansole keeps its own
apr22-frozen file.
"""

from utils import llm
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

# Max words -- keeps output tokens predictable for cost estimation.
MAX_SUMMARY_WORDS = 150


def _load_prompt(bucket):
    return load_prompt_module("general", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    prompt = _load_prompt(bucket).format(
        narrative=student["narrative"],
        max_words=MAX_SUMMARY_WORDS,
    )
    return llm.call(prompt, model=model)
