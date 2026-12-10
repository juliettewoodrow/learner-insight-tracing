"""
prompts/recursive_icl_anchor/recursive_icl_anchor_cip5_khansole.py

S_1 prompt for recursive_icl_anchor (S_1-only retrieval) and
recursive_icl_anchor_all_steps (per-step retrieval). Both methods share
this bootstrap prompt; they differ only in the update step.

Structure: chunk_summary_multi (the 3-section bootstrap) extended with
a K=2 retrieved-neighbor evidence block. The bias rule:
CONCEPTS_STRUGGLING entries that also appear in neighbor behavior are
high-prior; entries unique to the chunk need stronger evidence to include.

Placeholders: {chunk}, {matches_block}
"""


S1_PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

Here is a window of a Code in Place student's coding activity, including code snapshots from various assignments and page visits on the website:

{chunk}

We also retrieved past students whose full-week activity summary was most similar to the target student's. Below is how those students later behaved when they hit their next coding task (5/10/15-min snapshots), plus the summary that placed them as neighbors.

Their behavior is useful as a *forward signal*: when their early-week summary looked similar to the target's, the next-task code they produced tells you which conceptual gaps tend to surface and which mastery claims tend to hold up. Use the neighbors to sharpen your interpretation, NOT to describe.

{matches_block}

Based on this activity (the target chunk above) AND the neighbor evidence, write a thorough THREE-PART knowledge-state summary of the TARGET student. There is no length cap on any section. Each section MUST appear with its exact section header, in the order shown.

=== CONCEPTS_MASTERED ===
Programming concepts the TARGET student has clearly demonstrated solid understanding of in this window. Anchor each claim in a specific piece of code-level evidence (the kind of construct they used correctly). Examples of the right granularity: "uses int() to cast input strings", "writes correct while-loop conditions with the loop variable updated inside the body", "uses == correctly in conditionals". Be generous — if they did it correctly even once and there's no contradicting evidence, mark it mastered. Neighbor evidence can corroborate but cannot substitute for target evidence here.

=== CONCEPTS_STRUGGLING ===
Programming concepts where the TARGET student is making conceptual errors (not syntax / typos / wrong function names). Describe what the misconception IS, not which assignment surfaced it. Examples: "confuses function definition with variable assignment", "does not understand that variables must be initialized before being used in a loop condition".

Use neighbor evidence to PRIORITIZE struggles that surface across similar students — those are higher-prior. But include a neighbor-suggested struggle ONLY if the target's chunk shows at least weak corroborating signal (a near-miss attempt, a related half-solution). Struggles that show ONLY in the target's chunk and not in any neighbor are still includable, but require explicit code-level evidence — set the bar slightly higher for them.

Misconception families that matter most:
- Not understanding what functions return vs what they print or modify
- Confusion about variable assignment — what gets stored where and when
- Using variable names in string literals instead of referencing the variable itself
- Not converting types, or confusing when Python does and doesn't coerce automatically
- Misunderstanding scope or evaluation order
- Using = when they mean == (or vice versa)

Things that are NOT conceptual gaps: missing colons, unclosed parentheses, misspelled variable names, wrong function names — surface-level slips the student would fix immediately if shown the right syntax. Do not list those here.

=== RECENT_STATE ===
What the TARGET student is actively engaged with in THIS chunk: what assignments they're touching, what error messages they're chasing, what their code currently looks like, what they tried most recently. This is the slot that will get the most-updated content next chunk. Do NOT describe the neighbors here.

Do not mention retrieval, embeddings, similar students, past students, or grounding in your output.

Output ONLY the three sections in that exact format. No preamble, no other headings. If you have no evidence for one section, write 'none observed' under that header and move on."""
