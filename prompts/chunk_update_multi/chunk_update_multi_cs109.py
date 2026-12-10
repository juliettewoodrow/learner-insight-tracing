"""
prompts/chunk_update_multi/chunk_update_multi_cs109.py

Course-shared 3-section update prompt for cs109_* buckets. Probability/
statistics focus, same update rules as the cip5 / falconcode variants
(mastered carries forward; struggling persists by default; recent_state
replaced wholesale).

Placeholders: {prior_summary}, {recent_activity}
"""


PROMPT = """You are an expert teacher at Stanford University with years of experience teaching CS109 — Stanford's introduction to probability and statistics for computer scientists, taught with Python.

Earlier you maintained the following 3-section knowledge-state summary of a CS109 student:

\"\"\"
{prior_summary}
\"\"\"

Since then, the student has been doing more coding. Here is the activity log for the newer activity:

{recent_activity}

Your task: write an updated 3-section knowledge-state summary. Use the same exact section headers, in the same order. There is no length cap on any section.

Update rules per section:

=== CONCEPTS_MASTERED ===
Carry forward every claim from the prior section. Mastered probability/statistics concepts almost never need to be revoked. Add new mastery claims that the new activity demonstrates. Only drop or weaken a prior claim if the new activity *directly contradicts* it (e.g. the student now misuses something they had previously used correctly).

=== CONCEPTS_STRUGGLING ===
Carry forward claims from the prior section by default — probabilistic-reasoning gaps persist across topics. Update based on the new activity:
  - If the new activity shows the student RESOLVED a prior struggle, soften or remove that claim.
  - If the new activity shows the same struggle persisting, keep it.
  - If the new activity shows a NEW misconception not in the prior summary, add it.
  - If the new activity doesn't speak to a prior struggle either way, KEEP IT. Persistent claims don't need fresh evidence in every chunk.

Remember: NOT Python typos. The exception worth flagging is "math is right in comments/pseudo-code but the Python doesn't match" — that IS a conceptual signal.

=== RECENT_STATE ===
REPLACE this section wholesale with what the NEW chunk shows. Which pset/questions, conceptual blockers, code structures is the student now engaged with? This section captures the most recent activity only; prior recent-state content is discarded.

Output ONLY the three sections in that exact format. No preamble, no other headings, no diff against the prior. If you have no evidence for a section, write 'none observed' and move on."""
