"""
last_chunk_only.py -- forgetting baseline for the recursive-chunk experiment.

Splits the narrative into the same N=4 chunks as methods/recursive_chunk.py,
then summarizes ONLY the last chunk (H_4). No prior, no memory of H_1..H_3.

Three-way contrast in the recursive design:
    full-history     general                       sees H_1..H_4 in one shot
    recursive        recursive_chunk               S_4 = chain(H_1..H_4)
    recent           last_chunk_only       (this)      summary(H_4) only
    cumulative recent cumulative_recent            summary(H_3 + H_4)

The recursive vs recent gap is what tells us whether the recursive update
is preserving information from earlier chunks beyond what's redundant with
the most recent chunk.

Uses the SAME chunk_summary prompt as recursive_chunk's S_1 step, so the
"summarize one chunk of activity" task is identical -- the only difference
across last_chunk_only and recursive_chunk's S_1 is which chunk is consumed.
This makes the last_chunk_only -> recursive_chunk path a clean ablation.

Skipped (same rule as recursive_chunk) when the narrative produces fewer
than N=4 chunks.
"""

from utils import llm
from utils.narrative_chunks import chunk_narrative
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

N_CHUNKS = 4
MAX_SUMMARY_WORDS = 150


def generate(student, model):
    bucket = student["_bucket"]
    narrative = student["narrative"]

    chunks, split_info = chunk_narrative(narrative, n_chunks=N_CHUNKS)
    # Pick what to feed the prompt: the last chunk if we got >=1; otherwise
    # fall back to the full narrative for 0-event students (matches how the
    # baseline LLM methods handle them -- they produce a short "minimal
    # activity" summary).
    fallback = len(chunks) < N_CHUNKS
    chunk_text = chunks[-1]["text"] if chunks else narrative
    prompt = load_prompt_module("chunk_summary", bucket).PROMPT.format(
        chunk=chunk_text,
        max_words=MAX_SUMMARY_WORDS,
    )
    result = {
        "summary": llm.call(prompt, model=model),
        "split_info": split_info,
        "skipped": False,
    }
    if fallback:
        result["fallback_single_call"] = True
    return result
