"""
prompts/chunk_update_multi/chunk_update_multi_falconcode.py

Multi-summary update step for falconcode_* buckets.
See chunk_update_multi_cip5_khansole.py for rationale.

Placeholders: {prior_summary}, {recent_activity}
"""


PROMPT = """You are an expert teacher with years of experience teaching introductory Python (CS110, the introduction-to-computing course at the U.S. Air Force Academy). Most of your students are absolute beginners to programming.

Earlier you maintained the following 3-section knowledge-state summary of a CS110 student:

\"\"\"
{prior_summary}
\"\"\"

Since then, the student has been doing more coding. Here is the activity log for the newer activity:

{recent_activity}

Your task: write an updated 3-section knowledge-state summary. Use the same exact section headers, in the same order. There is no length cap on any section.

Update rules per section:

=== CONCEPTS_MASTERED ===
Carry forward every claim from the prior section. Mastered concepts almost never need to be revoked. Add new mastery claims that the new activity demonstrates. Only drop or weaken a prior claim if the new activity *directly contradicts* it.

=== CONCEPTS_STRUGGLING ===
Carry forward claims from the prior section by default — conceptual gaps persist across topics. Update based on the new activity:
  - If the new activity shows the student RESOLVED a prior struggle, soften or remove that claim.
  - If the new activity shows the same struggle persisting, keep it.
  - If the new activity shows a NEW misconception not in the prior summary, add it.
  - If the new activity doesn't speak to a prior struggle either way, KEEP IT.

=== RECENT_STATE ===
REPLACE this section wholesale with what the NEW chunk shows. What lessons / labs / projects, errors, code structures is the student now engaged with? Prior recent-state content is discarded.

Output ONLY the three sections in that exact format. No preamble, no other headings, no diff against the prior."""
