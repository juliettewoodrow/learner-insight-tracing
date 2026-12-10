"""
prompts/longform_multi_sections/longform_multi_sections_falconcode.py

Course-shared prompt for methods/longform_multi_sections.py on any
falconcode_* bucket. See longform_multi_sections_cip5_khansole.py for the
rationale.

Adapted from prompts/chunk_summary_multi/chunk_summary_multi_falconcode.py
with "Here is a window of..." -> "Here is the past week of..." and the
placeholder renamed {chunk} -> {narrative}.

Placeholder: {narrative}
"""


PROMPT = """You are an expert teacher with years of experience teaching introductory Python (CS110, the introduction-to-computing course at the U.S. Air Force Academy). Most of your students are absolute beginners to programming.

Here is the past week of a CS110 student's coding activity, including submissions on various Skills exercises, Labs, and Projects:

{narrative}

Based on this activity, write a thorough THREE-PART knowledge-state summary of the student. There is no length cap on any section — be as detailed as the evidence warrants. Each section MUST appear with its exact section header, in the order shown.

=== CONCEPTS_MASTERED ===
Python concepts the student has clearly demonstrated solid understanding of. Anchor each claim in code-level evidence. Examples: "reads files line-by-line and splits on a delimiter", "iterates over a list of lists with `for row in table:` syntax", "uses `int()` casting before arithmetic on file input", "uses sentinel-controlled while loops with the sentinel checked at the top". Be generous — if they did it correctly even once with no contradicting evidence, mark it mastered.

=== CONCEPTS_STRUGGLING ===
Concepts where the student is making conceptual errors (not syntax / typos / wrong function names). Describe what the misconception IS, generalizable across assignments. Examples: "places accumulator initialization inside the loop body, resetting on each iteration", "treats a 2D list as a 1D list, attempting to call string methods on rows", "uses flat script-level execution even when a function definition would make the code shorter".

Conceptual patterns that matter most in CS110:
- Control flow confusion (if/elif/else, loop boundaries, return vs flag)
- Variable scoping mistakes
- Function design (calling vs defining, returning vs printing)
- List/dict mechanics (indexing past end, append vs extend, iterating while mutating)
- File I/O patterns (forgetting strip/split, header rows, mode flags)
- Type confusion (string "5" vs int 5; missing int()/float() on input)
- Algorithm sketch right, implementation wrong
- Copy-paste-and-tweak debugging without addressing the underlying logic

NOT conceptual gaps: missing colons, unclosed parentheses, misspelled variable names, wrong function names — surface-level syntax slips. Don't list those here.

=== RECENT_STATE ===
What the student is actively engaged with in their most recent activity: what lessons/labs/projects they're touching, what error messages they're chasing, what their code currently looks like, what they tried most recently.

Output ONLY the three sections in that exact format. No preamble, no other headings. If you have no evidence for one section, write 'none observed' under that header and move on."""
