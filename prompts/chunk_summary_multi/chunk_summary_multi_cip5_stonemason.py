"""
prompts/chunk_summary_multi/chunk_summary_multi_cip5_stonemason.py

Verbatim copy of chunk_summary_multi_cip5_khansole.py — Code in Place shared body.

Placeholder: {chunk}
"""


PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

Here is a window of a Code in Place student's coding activity, including code snapshots from various assignments and page visits on the website:

{chunk}

Based on this activity, write a thorough THREE-PART knowledge-state summary of the student. There is no length cap on any section — be as detailed as the evidence warrants. Each section MUST appear with its exact section header, in the order shown.

=== CONCEPTS_MASTERED ===
Programming concepts the student has clearly demonstrated solid understanding of in this window. Anchor each claim in a specific piece of code-level evidence (the kind of construct they used correctly). Examples of the right granularity: "uses int() to cast input strings", "writes correct while-loop conditions with the loop variable updated inside the body", "uses == correctly in conditionals", "passes arguments to functions and returns values appropriately". Be generous here — if the student did it correctly even once and there's no contradicting evidence, mark it mastered.

=== CONCEPTS_STRUGGLING ===
Programming concepts where the student is making conceptual errors (not syntax / typos / wrong function names). Same granularity as above; describe what the misconception IS, not just which assignment surfaced it. Examples: "confuses function definition with variable assignment", "treats compound conditionals like 'or "Joke"' as equality propagation", "does not understand that variables must be initialized before being used in a loop condition".

Misconception families that matter most:
- Not understanding what functions return vs what they print or modify
- Confusion about variable assignment — what gets stored where and when
- Using variable names in string literals instead of referencing the variable itself
- Not converting types, or confusing when Python does and doesn't coerce automatically
- Misunderstanding scope or evaluation order
- Using = when they mean == (or vice versa)

Things that are NOT conceptual gaps: missing colons, unclosed parentheses, misspelled variable names, wrong function names — surface-level slips the student would fix immediately if shown the right syntax. Do not list those here.

=== RECENT_STATE ===
What the student is actively engaged with in this chunk: what assignments they're touching, what error messages they're chasing, what their code currently looks like, what they tried most recently. This is the slot that will get the most-updated content next chunk.

Output ONLY the three sections in that exact format. No preamble, no other headings. If you have no evidence for one section, write 'none observed' under that header and move on."""
