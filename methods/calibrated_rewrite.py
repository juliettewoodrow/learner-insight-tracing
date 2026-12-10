"""
calibrated_rewrite.py -- Variant A: post-hoc calibration of the `general` summary.

Two-pass:
  1. DRAFT  -- call methods.general.generate(student, model) for the base summary.
              This dispatches per-bucket, so cip5_khansole hits the apr22-frozen
              general prompt; cs109_* hits general_cs109; etc. Cache hits make
              pass 1 free if the draft already exists.
  2. REWRITE -- re-prompt with narrative + draft + calibration instructions; the
                output replaces the draft as the method's "summary" field.

The rewrite PROMPT lives per-target under
prompts/calibrated_rewrite/calibrated_rewrite_<bucket>.py.

Returns a dict so the per-student JSON keeps both the draft and the rewrite,
which lets view.py (and downstream analyses) diff the two side-by-side. The
"summary" key is what scorers consume.

Caching note: the rewrite cache key is sha256(model + rewrite_prompt) where
rewrite_prompt embeds the verbatim general-summary text. Anything that
regenerates `general` (prompt edit, model change) silently invalidates the
rewrite cache too -- which is the right behavior, but worth knowing.
"""

from utils import llm
from utils.prompts import load_prompt_module
from methods import general


DEFAULT_MODEL = "gemini-3.1-pro-preview"
BASE_MODEL = "gemini-3.1-pro-preview"   # draft (pass 1) model

MAX_SUMMARY_WORDS = 150


def _load_prompt(bucket):
    return load_prompt_module("calibrated_rewrite", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]

    # Pass 1: draft summary via methods.general (per-bucket prompt dispatch).
    draft = general.generate(student, BASE_MODEL)

    # Pass 2: rewrite for calibrated language.
    prompt = _load_prompt(bucket).format(
        narrative=student["narrative"],
        general_summary=draft,
        max_words=MAX_SUMMARY_WORDS,
    )
    rewritten = llm.call(prompt, model=model)

    return {
        "summary": rewritten,
        "draft_summary": draft,
        "draft_method": "general",
        "draft_model": BASE_MODEL,
    }
