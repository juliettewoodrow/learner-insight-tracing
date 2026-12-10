"""
longform_conceptual.py -- single LLM call, full 7-day narrative, no word cap,
                          cross-assignment concept framing.

Ablation companion to methods/recursive_chunk_v2.py. Same prompt body, same
no-cap policy, same cross-assignment framing -- but only ONE LLM call over
the full narrative instead of 4 recursive update steps.

Why this method exists:
  recursive_chunk_v2 outperformed `general` at n=100. The chain has two
  potentially-helpful features: (a) the v2 prompt (no cap, conceptual
  framing), and (b) the recursive update step itself. This method runs only
  feature (a) so the diff `recursive_chunk_v2 - longform_conceptual` isolates
  the value of (b).

Prompt files: prompts/longform_conceptual/longform_conceptual_<bucket>.py with
the usual course-shared falconcode fallback via utils.prompts.

Placeholder in the prompt: {narrative}
"""

from utils import llm
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"


def generate(student, model):
    bucket = student["_bucket"]
    prompt = load_prompt_module("longform_conceptual", bucket).PROMPT.format(
        narrative=student["narrative"],
    )
    return llm.call(prompt, model=model)
