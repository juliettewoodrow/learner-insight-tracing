"""
prompts/recursive_icl_anchor_all_steps/recursive_icl_anchor_all_steps_cs109.py

Course-shared UPDATE_PROMPT for the recursive_icl_anchor_all_steps ablation
on any cs109_* bucket. Per-step retrieval (query = S_{i-1}) with 3-section
update rules. Probability/statistics focus.

Placeholders: {prior_summary}, {recent_activity}, {matches_block}
"""


UPDATE_PROMPT = """You are an expert teacher at Stanford University with years of experience teaching CS109 — Stanford's introduction to probability and statistics for computer scientists, taught with Python.

Earlier you maintained the following 3-section knowledge-state summary of a CS109 student:

\"\"\"
{prior_summary}
\"\"\"

Since then, the student has been doing more coding. Here is the activity log for the newer activity:

{recent_activity}

We also re-retrieved past CS109 students whose CURRENT state (as captured in the prior summary above) is most similar to the target student's. Below is how those students later behaved on the next coding task. Use them as a *forward signal* for which claims to PRIORITIZE keeping or adding — not as text to describe.

{matches_block}

Your task: write an updated 3-section knowledge-state summary of the TARGET student. Use the same exact section headers, in the same order. There is no length cap on any section.

Update rules per section:

=== CONCEPTS_MASTERED ===
Carry forward every claim from the prior section. Mastered probability/statistics concepts almost never need to be revoked. Add new mastery claims that the new activity demonstrates. Only drop or weaken a prior claim if the new activity *directly contradicts* it. Neighbor evidence can corroborate a new mastery claim but cannot substitute for evidence in the target's recent activity.

=== CONCEPTS_STRUGGLING ===
Carry forward claims from the prior section by default — probabilistic-reasoning gaps persist across topics. Update based on the new activity:
  - If the new activity shows the student RESOLVED a prior struggle, soften or remove that claim.
  - If the new activity shows the same struggle persisting, keep it.
  - If the new activity shows a NEW misconception not in the prior summary, add it.
  - If the new activity doesn't speak to a prior struggle either way, KEEP IT.

Use neighbor evidence to PRIORITIZE which new struggles to add: a misconception that appears across the retrieved neighbors AND has at least weak corroborating signal in the target's recent activity is high-prior. A neighbor-suggested struggle with NO corroboration in the target's activity should be excluded; do not enumerate neighbor failure modes.

Remember: NOT Python typos. The exception worth flagging is "math is right in comments/pseudo-code but the Python doesn't match" — that IS a conceptual signal.

=== RECENT_STATE ===
REPLACE this section wholesale with what the NEW chunk shows. Which pset/questions, conceptual blockers, code structures is the student now engaged with? This section captures the most recent activity only; prior recent-state content is discarded. Do NOT describe the neighbors here.

Do not mention retrieval, embeddings, similar students, past students, or grounding in your output.

Output ONLY the three sections in that exact format. No preamble, no other headings, no diff against the prior. If you have no evidence for a section, write 'none observed' and move on."""
