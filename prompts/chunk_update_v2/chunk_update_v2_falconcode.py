"""
prompts/chunk_update_v2/chunk_update_v2_falconcode.py

V2 = no drop-unconfirmed-claims instruction + no word limit.
See chunk_update_v2_cip5_khansole.py for rationale.

Placeholders: {prior_summary}, {recent_activity}
"""


PROMPT = """You are an expert teacher with years of experience teaching introductory Python (CS110, the introduction-to-computing course at the U.S. Air Force Academy). Most of your students are absolute beginners to programming.

Earlier you maintained the following knowledge-state summary of a CS110 student:

\"\"\"
{prior_summary}
\"\"\"

Since then, the student has been doing more coding. Here is the activity log for the newer activity:

{recent_activity}

Your task: write a new knowledge-state summary of this student that integrates BOTH the prior summary and the new activity. There is no length cap — be as detailed as the evidence warrants.

How to decide what goes in the new summary:
- Use the prior summary as your current best understanding of the student. Carry forward claims it contains.
- Update those claims using the new activity: strengthen what the new evidence confirms, soften or revise what it contradicts, and add anything important that the new activity reveals.
- It is OK to keep claims from the prior summary even when the new activity doesn't speak to them directly — particularly deep conceptual gaps that plausibly persist across topics.

CRITICAL framing instruction:
Describe the student's underlying programming-concept understanding so that the summary applies to *any* assignment they might work on next, not just the specific assignments visible here. Structure the summary around concepts, not assignment names.

In CS110, Python *is* the subject. Conceptual patterns that matter most:

- Control flow confusion — when to use `if/elif/else` vs separate `if`s, loop boundaries (off-by-one), early `return` vs setting a flag, nested loops misorganized
- Variable scoping mistakes — modifying a global from inside a function without `global`, shadowing a parameter, expecting a function-local change to persist
- Function design — calling vs defining, returning vs printing, forgetting `return` so the value is `None`, mutating an argument when a fresh value was needed
- List/dict mechanics — indexing past the end, confusing `append` vs `extend`, iterating while mutating, mis-keyed dicts, treating `dict.get()` results inconsistently
- File I/O patterns — forgetting to `.strip()` or `.split()` after reading lines, mishandling the header row of a CSV, opening in the wrong mode, not closing
- Type confusion — comparing string `"5"` to int `5`, forgetting `int()`/`float()` on input
- Algorithm sketch right, implementation wrong — comments/pseudocode describe the correct approach but the translated Python doesn't match
- Copy-paste-and-tweak debugging — same buggy structure recurs across many submissions

If parts of the student's work look pasted from outside the editor, treat pasted content as weak evidence and lean on what they typed and edited directly.

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying programming concept.

Output only the new summary — no preamble, no headings, no list of assignment names, no diff against the prior."""
