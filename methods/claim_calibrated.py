"""
claim_calibrated.py -- Variant B: integrated calibration via latent claim
                                   decomposition.

One LLM call. The prompt instructs the model to internally decompose candidate
student-state claims, classify each by evidential support, drop unsupported
ones, and write only the final calibrated summary. No reasoning trace is
collected -- the output shape matches `general` / `task_aware` so the method
plugs into every scorer unchanged.

Compared to calibrated_rewrite (Variant A), this method does not see a draft
summary. The hypothesis is that calibration helps more when it shapes which
claims get included, not just how an existing summary is phrased.

The PROMPT lives per-target under
prompts/claim_calibrated/claim_calibrated_<bucket>.py. The cip5_khansole prompt
holds general_cip5_khansole.py's body verbatim through the "10% may be clean"
anchor and appends the calibration layer, so the only intervention vs
`general` is the calibration block.
"""

from utils import llm
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

MAX_SUMMARY_WORDS = 150


def _load_prompt(bucket):
    return load_prompt_module("claim_calibrated", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    prompt = _load_prompt(bucket).format(
        narrative=student["narrative"],
        max_words=MAX_SUMMARY_WORDS,
    )
    return llm.call(prompt, model=model)
