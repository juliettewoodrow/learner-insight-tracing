"""
prompts/longform_conceptual/longform_conceptual_falconcode.py

Course-shared prompt for methods/longform_conceptual.py on any falconcode_*
bucket. See longform_conceptual_cip5_khansole.py for the rationale.

Adapted from prompts/chunk_summary_v2/chunk_summary_v2_falconcode.py with
"Here is a window of..." -> "Here is the past week of..." and the placeholder
renamed {chunk} -> {narrative}.

Placeholder: {narrative}
"""


PROMPT = """You are an expert teacher with years of experience teaching introductory Python (CS110, the introduction-to-computing course at the U.S. Air Force Academy). Most of your students are absolute beginners to programming; the course is the gateway course every cadet takes regardless of major.

Here is the past week of a CS110 student's coding activity, including submissions on various Skills exercises, Labs, and Projects:

{narrative}

Based on this activity, write a thorough summary of this student's knowledge state: what Python concepts they understand well, what conceptual misconceptions they have, and what mistakes they tend to repeat. There is no length cap — be as detailed as the evidence warrants.

CRITICAL framing instruction:
Describe the student's underlying programming-concept understanding so that the summary applies to *any* assignment they might work on next, not just the specific assignments visible here. Do NOT structure the summary around assignment names; structure it around the concepts. A reader of this summary should be able to predict the student's behavior on a brand-new assignment they've never seen before.

Be specific and concrete in *how* a misconception manifests, but generalizable in *what* the misconception is.

In CS110, Python *is* the subject. Patterns that matter most:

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

Output only the summary — no preamble, no headings, no list of assignment names."""
