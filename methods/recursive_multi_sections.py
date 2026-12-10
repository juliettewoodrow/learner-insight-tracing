"""
recursive_multi_sections.py -- recursive update with a 3-section structured summary.

Identical chunking/recursion structure to recursive_chunk_v2; the only
difference is that the summary itself is split into three explicitly-tagged
sections:

    === CONCEPTS_MASTERED ===
    === CONCEPTS_STRUGGLING ===
    === RECENT_STATE ===

Each section has its own update rule (see chunk_update_multi prompt):
mastery-carries-forward, struggles-persist-by-default, recent-state-replaced.
This tests whether splitting the summary by time-constant (stable vs.
volatile) helps the recursive update preserve information that the
free-text v1/v2 chains were dropping.

The final S_4 is returned in two forms:
  - `summary` field: a SINGLE concatenated blob (so the cpp scorer can
    feed it straight to the critic without special handling). The three
    sections are joined with double newlines and their headers preserved,
    so the critic still sees the structure.
  - `chain` field: the list of 4 raw multi-section strings (one per step)
    for inspection.

Skip rule matches the other recursive_* methods.
"""

from utils import llm
from utils.narrative_chunks import chunk_narrative
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"
N_CHUNKS = 4


def _summary_prompt(bucket):
    return load_prompt_module("chunk_summary_multi", bucket).PROMPT


def _update_prompt(bucket):
    return load_prompt_module("chunk_update_multi", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    narrative = student["narrative"]

    chunks, split_info = chunk_narrative(narrative, n_chunks=N_CHUNKS)
    if len(chunks) < N_CHUNKS:
        # Fallback: narrative has fewer than N_CHUNKS events (including the
        # 0-event case where the chunker returns no chunks). Run the
        # chunk_summary_multi prompt ONCE on the full narrative as-is. The
        # 3-section output structure is preserved; the multi-step chain is
        # collapsed. Tagged with fallback_single_call so downstream readers
        # can distinguish from full-chain summaries. Matches how the
        # baseline LLM methods (general, etc.) handle these students.
        s = llm.call(
            _summary_prompt(bucket).format(chunk=narrative),
            model=model,
        )
        return {
            "summary": s,
            "chain": [s],
            "split_info": split_info,
            "skipped": False,
            "fallback_single_call": True,
        }

    s = llm.call(
        _summary_prompt(bucket).format(chunk=chunks[0]["text"]),
        model=model,
    )
    chain = [s]
    update_p = _update_prompt(bucket)
    for i in range(1, N_CHUNKS):
        s = llm.call(
            update_p.format(prior_summary=chain[-1], recent_activity=chunks[i]["text"]),
            model=model,
        )
        chain.append(s)

    # The final summary is the full multi-section blob; the cpp scorer reads
    # `summary` directly and the section structure shows up in the critic prompt.
    return {
        "summary": chain[-1],
        "chain": chain,
        "split_info": split_info,
        "skipped": False,
    }
