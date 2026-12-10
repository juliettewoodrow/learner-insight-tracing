"""
task_aware.py -- LLM summary that also sees the upcoming assignment.

Same as `general` but the prompt includes the assignment brief, asking the
model to predict mistakes specifically on that problem.

The PROMPT lives per-target under prompts/task_aware/task_aware_<bucket>.py.
The cip5_khansole file is the apr22-frozen verbatim text — do not edit it
in place.
"""

from utils import llm
from utils.assignment import KHANSOLE_ASSIGNMENT_BRIEF
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

MAX_SUMMARY_WORDS = 150


def _load_prompt(bucket):
    return load_prompt_module("task_aware", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    brief = student.get("_assignment_brief") or KHANSOLE_ASSIGNMENT_BRIEF
    prompt = _load_prompt(bucket).format(
        narrative=student["narrative"],
        assignment_brief=brief,
        max_words=MAX_SUMMARY_WORDS,
    )
    return llm.call(prompt, model=model)
