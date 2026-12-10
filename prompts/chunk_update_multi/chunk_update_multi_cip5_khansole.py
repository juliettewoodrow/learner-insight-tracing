"""
prompts/chunk_update_multi/chunk_update_multi_cip5_khansole.py

Multi-summary update step. Reads the prior 3-part summary plus new chunk;
emits an updated 3-part summary using the same section format.

The point of the split slots: each section has its own update rule.
  CONCEPTS_MASTERED        almost always carry forward; only add new ones.
                           Don't drop a mastery claim unless the new activity
                           directly contradicts it.
  CONCEPTS_STRUGGLING      update based on whether the misconception still
                           manifests. If new activity shows the student has
                           resolved a prior misconception, soften / drop it.
                           Keep persistent claims even if the new chunk
                           doesn't speak to them.
  RECENT_STATE             REPLACE wholesale with what the new chunk shows.
                           This slot is volatile by design.

No word limit. Same output format as the S_1 prompt:

    === CONCEPTS_MASTERED ===
    <text>
    === CONCEPTS_STRUGGLING ===
    <text>
    === RECENT_STATE ===
    <text>

Placeholders:
  {prior_summary}     -- the previous 3-section summary
  {recent_activity}   -- the new chunk's text (header + events)
"""


PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

Earlier you maintained the following 3-section knowledge-state summary of a Code in Place student:

\"\"\"
{prior_summary}
\"\"\"

Since then, the student has been doing more coding. Here is the activity log for the newer activity:

{recent_activity}

Your task: write an updated 3-section knowledge-state summary. Use the same exact section headers, in the same order. There is no length cap on any section.

Update rules per section:

=== CONCEPTS_MASTERED ===
Carry forward every claim from the prior section. Mastered concepts almost never need to be revoked. Add new mastery claims that the new activity demonstrates. Only drop or weaken a prior claim if the new activity *directly contradicts* it (e.g. the student now misuses something they had previously used correctly).

=== CONCEPTS_STRUGGLING ===
Carry forward claims from the prior section by default — conceptual gaps persist across topics. Update based on the new activity:
  - If the new activity shows the student RESOLVED a prior struggle (e.g. they now correctly use something they previously struggled with), soften or remove that claim.
  - If the new activity shows the same struggle persisting, keep it.
  - If the new activity shows a NEW misconception not in the prior summary, add it.
  - If the new activity doesn't speak to a prior struggle either way, KEEP IT. Persistent claims don't need fresh evidence in every chunk.

=== RECENT_STATE ===
REPLACE this section wholesale with what the NEW chunk shows. What assignments / errors / code structures is the student now engaged with? This section captures the most recent activity only; prior recent-state content is discarded.

Output ONLY the three sections in that exact format. No preamble, no other headings, no diff against the prior. If you have no evidence for a section, write 'none observed' and move on."""
