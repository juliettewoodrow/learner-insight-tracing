"""
recursive_icl_anchor_all_steps.py -- ablation of recursive_icl_anchor.

Same chain shape as recursive_icl_anchor, but retrieval fires at EVERY step
(S_1, S_2, S_3, S_4), with the query at step i equal to S_{i-1} (the
previous step's summary). For S_1, the query is the icl_similar_summary
draft (same as recursive_icl_anchor's S_1).

Why S_{i-1} as the query, not H_i (raw chunk narrative)?
  - The support pool's embedding index is built over `general` summaries.
  - Embedding H_i (raw narrative chunk) puts the query in a different
    vector subspace than the corpus -> retrieval quality degrades.
  - Using S_{i-1} keeps query in summary-space and conditions retrieval
    on current state-of-knowledge ("find students who were in a similar
    place at this point in their trajectory").

Pipeline:
  H_1..H_4 = chunk_narrative(narrative, n_chunks=4)
  draft = icl_similar_summary's draft-method.generate(student, BASE_MODEL)
  matches_1 = find_topk_by_summary(draft, support_pool, K=2)
  S_1 = llm.call(S1_PROMPT.format(chunk=H_1.text, matches_block=matches_1))
  for i in 2..4:
    matches_i = find_topk_by_summary(S_{i-1}, support_pool, K=2)
    S_i = llm.call(UPDATE_PROMPT.format(prior_summary=S_{i-1},
                                         recent_activity=H_i.text,
                                         matches_block=matches_i))

Output shape matches recursive_icl_anchor, plus a `matches_chain` field
holding the K=2 retrieval at each step (so the diff vs the S_1-only
variant is inspectable).
"""

from utils import llm, icl
from utils import datasets as ds
from utils.narrative_chunks import chunk_narrative
from utils.prompts import load_prompt_module
from methods import icl_similar_summary


DEFAULT_MODEL = "gemini-3.1-pro-preview"
BASE_MODEL    = "gemini-3.1-pro-preview"

EMBED_MODEL   = "gemini-embedding-2"
EMBED_DIM     = 768

N_CHUNKS      = 4
K_NEIGHBORS   = 2
HORIZONS      = ("5min", "10min", "15min")
INCLUDE_NEIGHBOR_SUMMARY = True


def _s1_prompt(bucket):
    # Reuse the recursive_icl_anchor S_1 prompt so B and B' share the bootstrap.
    return load_prompt_module("recursive_icl_anchor", bucket).S1_PROMPT


def _update_prompt(bucket):
    return load_prompt_module("recursive_icl_anchor_all_steps", bucket).UPDATE_PROMPT


def _retrieve(query_text, support, support_summary_method):
    support_summaries_dir = str(ds.summaries_dir(support, support_summary_method))
    matches = icl.find_topk_by_summary(
        query_text, support_summaries_dir, support_set=support, k=K_NEIGHBORS,
        model=EMBED_MODEL, output_dim=EMBED_DIM,
    )
    block = "\n\n".join(
        icl.render_match_block(m,
                               include_horizon=HORIZONS,
                               include_summary=INCLUDE_NEIGHBOR_SUMMARY)
        for m in matches
    )
    return matches, block, support_summaries_dir


def _match_records(matches):
    return [
        {
            "uid": m["uid"],
            "similarity": m["similarity"],
            "similarity_traits": m["similarity_traits"],
            "summary": m["summary"],
            "khansole_5min_snippet":  m.get("khansole_5min_snippet"),
            "khansole_10min_snippet": m.get("khansole_10min_snippet"),
            "khansole_15min_snippet": m.get("khansole_15min_snippet"),
        }
        for m in matches
    ]


def generate(student, model):
    bucket = student["_bucket"]
    narrative = student["narrative"]

    chunks, split_info = chunk_narrative(narrative, n_chunks=N_CHUNKS)

    draft_method = icl_similar_summary._draft_method_for(bucket)
    support_summary_method = icl_similar_summary._support_summary_method_for(bucket)
    support = student.get("_support_set", "cip4_pool")

    # S_1 bootstrap: query = full-narrative draft (matches icl_similar_summary
    # and recursive_icl_anchor exactly so the S_1 cache hits).
    draft = draft_method.generate(student, BASE_MODEL)
    matches_1, block_1, support_dir = _retrieve(draft, support, support_summary_method)

    # Fallback when narrative has fewer than N_CHUNKS events: run the S_1
    # ICL-anchored prompt ONCE on the full narrative. With only one step,
    # the all_steps semantics collapses to recursive_icl_anchor (same S_1).
    if len(chunks) < N_CHUNKS:
        s = llm.call(
            _s1_prompt(bucket).format(chunk=narrative, matches_block=block_1),
            model=model,
        )
        return {
            "summary": s,
            "chain": [s],
            "matches_chain": [_match_records(matches_1)],
            "split_info": split_info,
            "skipped": False,
            "fallback_single_call": True,
            "draft_summary": draft,
            "k_neighbors": K_NEIGHBORS,
            "horizons": list(HORIZONS),
            "include_neighbor_summary": INCLUDE_NEIGHBOR_SUMMARY,
            "embed_model": EMBED_MODEL,
            "embed_dim": EMBED_DIM,
            "support_set": support,
            "support_summaries_dir": support_dir,
        }

    s = llm.call(
        _s1_prompt(bucket).format(chunk=chunks[0]["text"], matches_block=block_1),
        model=model,
    )
    chain = [s]
    matches_chain = [_match_records(matches_1)]

    # S_2..S_4: per-step retrieval with query = S_{i-1}.
    update_p = _update_prompt(bucket)
    for i in range(1, N_CHUNKS):
        matches_i, block_i, _ = _retrieve(chain[-1], support, support_summary_method)
        s = llm.call(
            update_p.format(
                prior_summary=chain[-1],
                recent_activity=chunks[i]["text"],
                matches_block=block_i,
            ),
            model=model,
        )
        chain.append(s)
        matches_chain.append(_match_records(matches_i))

    return {
        "summary": chain[-1],
        "chain": chain,
        "matches_chain": matches_chain,
        "split_info": split_info,
        "skipped": False,
        "draft_summary": draft,
        "k_neighbors": K_NEIGHBORS,
        "horizons": list(HORIZONS),
        "include_neighbor_summary": INCLUDE_NEIGHBOR_SUMMARY,
        "embed_model": EMBED_MODEL,
        "embed_dim": EMBED_DIM,
        "support_set": support,
        "support_summaries_dir": support_dir,
    }
