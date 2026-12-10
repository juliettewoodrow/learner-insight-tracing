"""
prompts/recursive_icl_anchor/recursive_icl_anchor_falconcode.py

S_1 prompt for recursive_icl_anchor and recursive_icl_anchor_all_steps on
every falconcode_* bucket (resolved via course-shared fallback in
utils.prompts). Mirrors recursive_icl_anchor_cip5_khansole.py's structure.

Placeholders: {chunk}, {matches_block}
"""


S1_PROMPT = """You are an expert teacher with years of experience teaching introductory Python (CS110, the introduction-to-computing course at the U.S. Air Force Academy). Most of your students are absolute beginners to programming.

Here is a window of a CS110 student's coding activity, including submissions on various Skills exercises, Labs, and Projects:

{chunk}

We also retrieved past CS110 students whose full-week activity summary was most similar to the target student's. Below is how those students later behaved when they hit their next coding task (5/10/15-min snapshots), plus the summary that placed them as neighbors.

Their behavior is useful as a *forward signal*: when their early-week summary looked similar to the target's, the next-task code they produced tells you which conceptual gaps tend to surface and which mastery claims tend to hold up. Use the neighbors to sharpen your interpretation, NOT to describe.

{matches_block}

Based on this activity (the target chunk above) AND the neighbor evidence, write a thorough THREE-PART knowledge-state summary of the TARGET student. There is no length cap on any section. Each section MUST appear with its exact section header, in the order shown.

=== CONCEPTS_MASTERED ===
Python concepts the TARGET student has clearly demonstrated solid understanding of. Anchor each claim in code-level evidence. Examples: "reads files line-by-line and splits on a delimiter", "iterates over a list of lists with `for row in table:` syntax", "uses `int()` casting before arithmetic on file input", "uses sentinel-controlled while loops with the sentinel checked at the top". Be generous — if they did it correctly even once with no contradicting evidence, mark it mastered. Neighbor evidence can corroborate but cannot substitute for target evidence here.

=== CONCEPTS_STRUGGLING ===
Concepts where the TARGET student is making conceptual errors (not syntax / typos / wrong function names). Describe what the misconception IS, generalizable across assignments. Examples: "places accumulator initialization inside the loop body, resetting on each iteration", "treats a 2D list as a 1D list, attempting to call string methods on rows", "uses flat script-level execution even when a function definition would make the code shorter".

Use neighbor evidence to PRIORITIZE struggles that surface across similar students — those are higher-prior. But include a neighbor-suggested struggle ONLY if the target's chunk shows at least weak corroborating signal (a near-miss attempt, a related half-solution). Struggles that show ONLY in the target's chunk and not in any neighbor are still includable, but require explicit code-level evidence — set the bar slightly higher for them.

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
What the TARGET student is actively engaged with in THIS chunk: what lessons/labs/projects they're touching, what error messages they're chasing, what their code currently looks like, what they tried most recently. The most volatile slot. Do NOT describe the neighbors here.

Do not mention retrieval, embeddings, similar students, past students, or grounding in your output.

Output ONLY the three sections in that exact format. No preamble, no other headings. If you have no evidence for one section, write 'none observed' under that header and move on."""
