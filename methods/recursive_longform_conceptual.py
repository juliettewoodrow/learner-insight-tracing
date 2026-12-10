"""
recursive_longform_conceptual.py -- recursive Markovian summary with v2 prompts.

Same N=4 chunking + recursive update structure as methods/recursive_chunk.py.
The only differences are:
  - chunk_summary_v2 prompt instead of chunk_summary (no word limit).
  - chunk_update_v2 prompt instead of chunk_update (no drop-unconfirmed-claims
    instruction; no word limit).

This tests two hypotheses raised after n=100 results came in below `general`:
  1. The 150-word cap was destroying recoverable information at each step.
  2. The "drop prior claims that aren't reflected in new activity" instruction
     was over-pruning -- maybe persistent conceptual claims that *would* have
     mattered for later chunks got dropped because they didn't recur in the
     immediately-next chunk.

If recursive_longform_conceptual closes the gap to general, both v1 prompt choices were
too aggressive. If it doesn't, the bottleneck itself is the limiting factor.

Same skip rule, same per-uid record shape (chain, split_info) as v1.
"""

from utils import llm
from utils.narrative_chunks import chunk_narrative
from utils.prompts import load_prompt_module


DEFAULT_MODEL = "gemini-3.1-pro-preview"

N_CHUNKS = 4


def _summary_prompt(bucket):
    return load_prompt_module("chunk_summary_v2", bucket).PROMPT


def _update_prompt(bucket):
    return load_prompt_module("chunk_update_v2", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    narrative = student["narrative"]

    chunks, split_info = chunk_narrative(narrative, n_chunks=N_CHUNKS)
    if len(chunks) < N_CHUNKS:
        # Fallback: narrative has fewer than N_CHUNKS events (including the
        # 0-event case). Run the chunk_summary_v2 prompt ONCE on the full
        # narrative as-is. Matches how baseline LLM methods handle these
        # students.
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

    return {
        "summary": chain[-1],
        "chain": chain,
        "split_info": split_info,
        "skipped": False,
    }
