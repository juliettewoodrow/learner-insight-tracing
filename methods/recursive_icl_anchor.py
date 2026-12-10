"""
recursive_icl_anchor.py -- recursive_multi_sections chain with K=2 neighbor
retrieval anchoring S_1 only.

Pipeline:
  H_1, H_2, H_3, H_4 = chunk_narrative(narrative, n_chunks=4)
  draft = icl_similar_summary's draft-method.generate(student, BASE_MODEL)
  matches = find_topk_by_summary(draft, support_pool, K=2)
  S_1 = llm.call(S1_PROMPT.format(chunk=H_1.text, matches_block=...))
  S_2 = llm.call(chunk_update_multi_PROMPT.format(prior_summary=S_1, recent_activity=H_2.text))
  S_3 = llm.call(chunk_update_multi_PROMPT.format(prior_summary=S_2, recent_activity=H_3.text))
  S_4 = llm.call(chunk_update_multi_PROMPT.format(prior_summary=S_3, recent_activity=H_4.text))

S_2..S_4 reuse the EXISTING chunk_update_multi prompt (no retrieval, no
change). This is the load-bearing design choice: it preserves the
Markov-sufficient update step that makes recursive_multi work, while
injecting neighbor signal exactly once at the bootstrap.

Output shape matches recursive_multi_sections.py:
  {"summary": S_4, "chain": [S_1..S_4], "split_info": ..., "matches": [...],
   "draft_summary": ..., "skipped": bool}

See methods/recursive_icl_anchor_all_steps.py for the every-step-retrieval
ablation. Compare the two to attribute "Markov-sufficiency vs state-conditioned
retrieval" share of any win.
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
    return load_prompt_module("recursive_icl_anchor", bucket).S1_PROMPT


def _update_prompt(bucket):
    # Reuse the recursive_multi update prompt verbatim — no retrieval at update step.
    return load_prompt_module("chunk_update_multi", bucket).PROMPT


def generate(student, model):
    bucket = student["_bucket"]
    narrative = student["narrative"]

    chunks, split_info = chunk_narrative(narrative, n_chunks=N_CHUNKS)

    # Retrieve K=2 neighbors using the icl_similar_summary draft as query.
    # We use the FULL-narrative draft (not a chunked draft) so the query
    # embedding lives in the same space as the support corpus (which is
    # general / general_v2 summaries built from full narratives).
    draft_method = icl_similar_summary._draft_method_for(bucket)
    support_summary_method = icl_similar_summary._support_summary_method_for(bucket)
    draft = draft_method.generate(student, BASE_MODEL)

    support = student.get("_support_set", "cip4_pool")
    support_summaries_dir = str(ds.summaries_dir(support, support_summary_method))
    matches = icl.find_topk_by_summary(
        draft, support_summaries_dir, support_set=support, k=K_NEIGHBORS,
        model=EMBED_MODEL, output_dim=EMBED_DIM,
    )
    matches_block = "\n\n".join(
        icl.render_match_block(m,
                               include_horizon=HORIZONS,
                               include_summary=INCLUDE_NEIGHBOR_SUMMARY)
        for m in matches
    )

    # Fallback when narrative has fewer than N_CHUNKS events: run the S_1
    # ICL-anchored prompt ONCE on the full narrative. The 3-section format
    # and K=2 neighbor grounding are preserved; only the multi-step chain
    # is collapsed.
    if len(chunks) < N_CHUNKS:
        s = llm.call(
            _s1_prompt(bucket).format(chunk=narrative, matches_block=matches_block),
            model=model,
        )
        return {
            "summary": s,
            "chain": [s],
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
            "support_summaries_dir": support_summaries_dir,
            "matches": [
                {"uid": m["uid"], "similarity": m["similarity"],
                 "similarity_traits": m["similarity_traits"], "summary": m["summary"],
                 "khansole_5min_snippet":  m.get("khansole_5min_snippet"),
                 "khansole_10min_snippet": m.get("khansole_10min_snippet"),
                 "khansole_15min_snippet": m.get("khansole_15min_snippet")}
                for m in matches
            ],
        }

    # S_1: 3-section bootstrap, grounded by K=2 neighbor exemplars.
    s = llm.call(
        _s1_prompt(bucket).format(chunk=chunks[0]["text"], matches_block=matches_block),
        model=model,
    )
    chain = [s]

    # S_2..S_4: standard recursive_multi update step, NO retrieval injection.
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
        "draft_summary": draft,
        "k_neighbors": K_NEIGHBORS,
        "horizons": list(HORIZONS),
        "include_neighbor_summary": INCLUDE_NEIGHBOR_SUMMARY,
        "embed_model": EMBED_MODEL,
        "embed_dim": EMBED_DIM,
        "support_set": support,
        "support_summaries_dir": support_summaries_dir,
        "matches": [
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
        ],
    }
