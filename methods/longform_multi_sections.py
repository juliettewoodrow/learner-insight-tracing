"""
longform_multi_sections.py -- single LLM call, full 7-day narrative, no word
cap, 3-section structured output (CONCEPTS_MASTERED / CONCEPTS_STRUGGLING /
RECENT_STATE).

Ablation companion to methods/recursive_multi.py. Same prompt body, same
structured output format -- but only ONE LLM call over the full narrative
instead of 4 recursive update steps.

Why this method exists:
  recursive_multi was the n=100 winner on falconcode (and a top performer on
  cip5). The chain has two potentially-helpful features: (a) the 3-section
  structured format, and (b) the recursive update step. This method runs
  only feature (a) so the diff `recursive_multi - longform_multi_sections`
  isolates the value of (b).

Prompt files: prompts/longform_multi_sections/longform_multi_sections_<bucket>.py
with the course-shared falconcode fallback via utils.prompts.

Placeholder in the prompt: {narrative}
"""

from utils import llm
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"


def generate(student, model):
    bucket = student["_bucket"]
    prompt = load_prompt_module("longform_multi_sections", bucket).PROMPT.format(
        narrative=student["narrative"],
    )
    return llm.call(prompt, model=model)
