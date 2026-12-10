"""
candidates.py -- Build the candidate list for a PromptNCE CONDITIONAL call.

Two sampling strategies:

  sample_distractors_same(user_id, pool, n, method)
      All distractors are OTHER students' summaries of the SAME method
      as y_true. Used by same-method scorers.

  sample_distractors_mixed(user_id, pool, n_per_method, methods, target_method)
      Balanced mix: (n_per_method - 1) same-method distractors + n_per_method
      distractors from each OTHER method in the mix pool. Used by
      mixed-method scorers.

After sampling, order_candidates() combines {y_true} ∪ distractors and
shuffles them into A/B/C/... positions deterministically.

All draws are seeded by user_id + method (+ a role tag), so re-running
the same scorer on the same pool produces byte-identical candidate lists
-- which means byte-identical prompts, which means cache hits. The seed
string matches the apr22 version for reproducibility.

Returned `ordered` is a list of 5-tuples:
    (label, text, is_true, source_uid, source_method)
"""

import random


CANDIDATE_LABELS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]


def _rng(seed):
    return random.Random(seed)


# ---- Same-method distractors ------------------------------------------------

def sample_distractors_same(user_id, pool, n, method):
    """
    Pick n OTHER students' summaries of the same method as y_true.
    Deterministic per user_id. Returns list of distractor dicts.
    """
    choices = [
        {"text": r["summaries"][method],
         "source_uid": r["user_id"],
         "source_method": method}
        for r in pool
        if r["user_id"] != user_id and r["summaries"].get(method)
    ]
    rng = _rng(user_id)  # matches apr22 seed (see archive/apr22_refactor for the new-seed toggle Juliette commented out)
    if n >= len(choices):
        return list(choices)
    return rng.sample(choices, n)


# ---- Mixed-method distractors -----------------------------------------------

def sample_distractors_mixed(user_id, pool, n_per_method, methods, target_method):
    """
    Build a balanced distractor set across `methods`:
        (n_per_method - 1) distractors from target_method
        n_per_method distractors from each OTHER method in `methods`

    `methods` is the mix pool. target_method must be in `methods`.
    Deterministic seeds: user_id + role tag.
    Returns a list of distractor dicts.
    """
    out = []

    # Same-method distractors (n_per_method - 1 of them)
    n_same = n_per_method - 1
    same_choices = [
        r for r in pool
        if r["user_id"] != user_id and r["summaries"].get(target_method)
    ]
    rng_same = _rng(f"{user_id}:same:{target_method}")
    chosen_same = (
        list(same_choices) if n_same >= len(same_choices)
        else rng_same.sample(same_choices, n_same)
    )
    for r in chosen_same:
        out.append({
            "text": r["summaries"][target_method],
            "source_uid": r["user_id"],
            "source_method": target_method,
        })

    # Other-method distractors (n_per_method of each)
    for om in methods:
        if om == target_method:
            continue
        om_choices = [
            r for r in pool
            if r["user_id"] != user_id and r["summaries"].get(om)
        ]
        rng_om = _rng(f"{user_id}:other:{om}")
        chosen_om = (
            list(om_choices) if n_per_method >= len(om_choices)
            else rng_om.sample(om_choices, n_per_method)
        )
        for r in chosen_om:
            out.append({
                "text": r["summaries"][om],
                "source_uid": r["user_id"],
                "source_method": om,
            })

    return out


# ---- Assemble + shuffle + render --------------------------------------------

def order_candidates(user_id, y_true_text, distractors, target_method):
    """
    Combine {y_true} ∪ distractors, shuffle deterministically, assign
    labels A/B/C/...

    Returns:
        ordered     -- list of 5-tuples (label, text, is_true, source_uid, source_method)
        true_label  -- the label holding y_true
    """
    items = [{
        "text": y_true_text,
        "is_true": True,
        "source_uid": user_id,
        "source_method": target_method,
    }]
    for d in distractors:
        items.append({
            "text": d["text"],
            "is_true": False,
            "source_uid": d["source_uid"],
            "source_method": d["source_method"],
        })

    rng = _rng(f"{user_id}:{target_method}")  # matches apr22 seed
    rng.shuffle(items)

    ordered = []
    true_label = None
    for i, it in enumerate(items):
        label = CANDIDATE_LABELS[i]
        ordered.append((
            label, it["text"], it["is_true"],
            it["source_uid"], it["source_method"],
        ))
        if it["is_true"]:
            true_label = label
    return ordered, true_label


def render_candidate_block(ordered, candidate_template):
    """Render ordered candidates into the string plugged into {candidate_block}."""
    return "\n\n".join(
        candidate_template.format(label=label, summary=text)
        for label, text, _, _, _ in ordered
    )


# ---- CPP: future-code distractors (inverted conditioning) -------------------
# CPP holds the SUMMARY fixed and asks which CODE FUTURE is the student's.
# Distractors are real future snapshots from other students at the same
# horizon. Seeded by (user_id, horizon, draw_idx) so the candidate set is
# paired across methods (method-independent), independent across horizons,
# and forward-compatible with M-draws stability runs (draw_idx in {0..M-1}).

def sample_distractor_futures(user_id, pool, n, horizon, draw_idx=0):
    """
    Pick n OTHER students' future code snapshots at the given horizon.
    Skips pool students missing a snapshot at this horizon.
    Returns list of dicts: {text, source_uid, horizon}.
    """
    choices = []
    for r in pool:
        if r["user_id"] == user_id:
            continue
        snap = (r.get("snapshots") or {}).get(horizon)
        if not snap:
            continue
        code = snap.get("code", "")
        if not code:
            continue
        choices.append({"text": code, "source_uid": r["user_id"], "horizon": horizon})
    rng = _rng(f"{user_id}:cpp:{horizon}:{draw_idx}")
    if n >= len(choices):
        return list(choices)
    return rng.sample(choices, n)


def order_future_candidates(user_id, y_true_code, distractors, horizon, draw_idx=0):
    """
    Combine {y_true} ∪ distractors, shuffle deterministically, assign A/B/C/...
    Returns (ordered, true_label) where ordered is a list of 5-tuples
    (label, code, is_true, source_uid, horizon).
    Shuffle seed is method-independent so the candidate ORDER is paired
    across methods on the same student-horizon.
    """
    items = [{
        "text": y_true_code, "is_true": True,
        "source_uid": user_id, "horizon": horizon,
    }]
    for d in distractors:
        items.append({
            "text": d["text"], "is_true": False,
            "source_uid": d["source_uid"], "horizon": d["horizon"],
        })
    rng = _rng(f"{user_id}:cpp:{horizon}:{draw_idx}:order")
    rng.shuffle(items)
    ordered = []
    true_label = None
    for i, it in enumerate(items):
        label = CANDIDATE_LABELS[i]
        ordered.append((
            label, it["text"], it["is_true"],
            it["source_uid"], it["horizon"],
        ))
        if it["is_true"]:
            true_label = label
    return ordered, true_label


def render_future_candidate_block(ordered, candidate_template):
    """Render ordered futures into the {candidate_block} string."""
    return "\n\n".join(
        candidate_template.format(label=label, code=text)
        for label, text, _, _, _ in ordered
    )


# ---- CPP variants with TRANSFORMED futures (english_desc, future_narrative) -
# Same identification game as CPP, but the candidate text is a TRANSFORM of
# the future code (LLM description, narrative, ...) rather than the raw code.
# Seeded identically to sample_distractor_futures so within-run distractor
# uids are paired across methods (and approximately paired with the raw-code
# CPP run when the available pool is the same).

def sample_distractor_future_texts(user_id, pool_with_texts, n, horizon, draw_idx=0):
    """
    Pick n OTHER students whose transformed-future text is available.
    pool_with_texts entries are dicts that already carry `future_text`
    (the LLM-produced transform). Same seed string as sample_distractor_futures
    so cross-method pairing is identical within this scorer.

    Returns list of dicts: {text, source_uid, horizon}.
    """
    choices = []
    for r in pool_with_texts:
        if r["user_id"] == user_id:
            continue
        text = r.get("future_text")
        if not text:
            continue
        choices.append({"text": text, "source_uid": r["user_id"], "horizon": horizon})
    rng = _rng(f"{user_id}:cpp:{horizon}:{draw_idx}")
    if n >= len(choices):
        return list(choices)
    return rng.sample(choices, n)


def render_transformed_candidate_block(ordered, candidate_template):
    """Render ordered transformed-future texts into the {candidate_block} string.
    Same shape as render_future_candidate_block but uses `{text}` as the
    template key (since the content is prose, not code)."""
    return "\n\n".join(
        candidate_template.format(label=label, text=text)
        for label, text, _, _, _ in ordered
    )


# ---- conditional_summary: summary distractors paired across methods --------
# conditional_summary inverts CPP -- conditioning on future code, picking
# among candidate summaries. To make cross-method comparisons paired (the
# same K-1 OTHER students serve as distractors regardless of which method's
# summary is the focal target), we seed sampling on (uid, horizon, draw_idx)
# only -- no method in the seed. Each method then renders that same set of
# distractor uids using its own summary text.

def sample_distractor_summary_uids(user_id, pool, n, horizon, draw_idx=0):
    """
    Pick n OTHER student uids deterministically per (user_id, horizon, draw_idx).
    Method-independent: same uids returned across methods so cross-method
    comparisons are paired. Caller renders each method's summary text.
    Returns list of uids (strings).
    """
    other_uids = [r["user_id"] for r in pool if r["user_id"] != user_id]
    rng = _rng(f"{user_id}:cond_summary:{horizon}:{draw_idx}")
    if n >= len(other_uids):
        return list(other_uids)
    return rng.sample(other_uids, n)


def order_summary_candidates(user_id, y_true_summary, distractor_uids,
                             pool, method, horizon, draw_idx=0):
    """
    Combine y_true (the focal student's summary for `method`) with the
    distractor uids' summaries for the same `method`, shuffle deterministically,
    assign A/B/C/... labels.

    Method-independent shuffle seed so the SAME (uid, horizon, draw) gets the
    same A/B/C positions for every method -- a method that puts mass on B
    refers to the same source uid regardless of which method is being scored.
    Returns (ordered, true_label) where ordered is a list of 5-tuples
    (label, summary_text, is_true, source_uid, source_method).
    """
    pool_by_uid = {r["user_id"]: r for r in pool}
    items = [{"text": y_true_summary, "is_true": True,
              "source_uid": user_id, "source_method": method}]
    for src in distractor_uids:
        rec = pool_by_uid.get(src)
        if rec is None:
            continue
        text = rec["summaries"].get(method)
        if not text:
            continue
        items.append({"text": text, "is_true": False,
                      "source_uid": src, "source_method": method})
    rng = _rng(f"{user_id}:cond_summary:{horizon}:{draw_idx}:order")
    rng.shuffle(items)
    ordered = []
    true_label = None
    for i, it in enumerate(items):
        label = CANDIDATE_LABELS[i]
        ordered.append((
            label, it["text"], it["is_true"],
            it["source_uid"], it["source_method"],
        ))
        if it["is_true"]:
            true_label = label
    return ordered, true_label


def render_summary_candidate_block(ordered, candidate_template):
    """Render ordered TBKSs into the {candidate_block} string."""
    return "\n\n".join(
        candidate_template.format(label=label, summary=text)
        for label, text, _, _, _ in ordered
    )
