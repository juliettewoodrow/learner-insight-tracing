"""
general_v2.py -- like general.py, but with a course-context block injected
                 before the narrative. The context block comes from
                 utils/course_context.py via dataset.json's course_context_ref;
                 the surrounding prompt prose is per-target so each course can
                 phrase its narrative framing correctly.

Forked from general.py so the retrieval pool and the eventual HyDE base for
CIP5 use the same prompt template, while leaving general.py (and its cached
CIP5 scores) untouched.

The PROMPT lives per-target under prompts/general_v2/general_v2_<bucket>.py.
"""

from utils import llm
from utils.course_context import CIP_CONTEXT
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

MAX_SUMMARY_WORDS = 150


def _load_prompt(bucket):
    return load_prompt_module("general_v2", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    # Course-context defaults to CIP for cache compatibility with existing CIP5 runs.
    # CS109 (and any future course) overrides via student["_course_context"], wired up
    # in generate.py from the bucket's dataset.json::course_context_ref.
    context = student.get("_course_context") or CIP_CONTEXT
    prompt = _load_prompt(bucket).format(
        course_context=context,
        narrative=student["narrative"],
        max_words=MAX_SUMMARY_WORDS,
    )
    return llm.call(prompt, model=model)
