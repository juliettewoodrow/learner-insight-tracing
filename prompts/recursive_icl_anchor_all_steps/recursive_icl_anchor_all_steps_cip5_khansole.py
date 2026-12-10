"""
prompts/recursive_icl_anchor_all_steps/recursive_icl_anchor_all_steps_cip5_khansole.py

UPDATE_PROMPT for the ablation method recursive_icl_anchor_all_steps.

Structure: chunk_update_multi (recursive_multi's update step) extended
with a K=2 retrieved-neighbor evidence block. Each step's retrieval is
keyed on the previous step's summary S_{i-1}, so the matches change as
the student's modeled state evolves.

Placeholders: {prior_summary}, {recent_activity}, {matches_block}
"""


UPDATE_PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

Earlier you maintained the following 3-section knowledge-state summary of a Code in Place student:

\"\"\"
{prior_summary}
\"\"\"

Since then, the student has been doing more coding. Here is the activity log for the newer activity:

{recent_activity}

We also re-retrieved past students whose CURRENT state (as captured in the prior summary above) is most similar to the target student's. Below is how those students later behaved on the next coding task. Use them as a *forward signal* for which claims to PRIORITIZE keeping or adding — not as text to describe.

{matches_block}

Your task: write an updated 3-section knowledge-state summary of the TARGET student. Use the same exact section headers, in the same order. There is no length cap on any section.

Update rules per section:

=== CONCEPTS_MASTERED ===
Carry forward every claim from the prior section. Mastered concepts almost never need to be revoked. Add new mastery claims that the new activity demonstrates. Only drop or weaken a prior claim if the new activity *directly contradicts* it (e.g. the student now misuses something they had previously used correctly). Neighbor evidence can corroborate a new mastery claim but cannot substitute for evidence in the target's recent activity.

=== CONCEPTS_STRUGGLING ===
Carry forward claims from the prior section by default — conceptual gaps persist across topics. Update based on the new activity:
  - If the new activity shows the student RESOLVED a prior struggle, soften or remove that claim.
  - If the new activity shows the same struggle persisting, keep it.
  - If the new activity shows a NEW misconception not in the prior summary, add it.
  - If the new activity doesn't speak to a prior struggle either way, KEEP IT.

Use neighbor evidence to PRIORITIZE which new struggles to add: a misconception that appears across the retrieved neighbors AND has at least weak corroborating signal in the target's recent activity is high-prior. A neighbor-suggested struggle with NO corroboration in the target's activity should be excluded; do not enumerate neighbor failure modes.

=== RECENT_STATE ===
REPLACE this section wholesale with what the NEW chunk shows. What assignments / errors / code structures is the student now engaged with? This section captures the most recent activity only; prior recent-state content is discarded. Do NOT describe the neighbors here.

Do not mention retrieval, embeddings, similar students, past students, or grounding in your output.

Output ONLY the three sections in that exact format. No preamble, no other headings, no diff against the prior. If you have no evidence for a section, write 'none observed' and move on."""
