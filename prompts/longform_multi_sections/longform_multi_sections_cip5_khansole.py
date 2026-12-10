"""
prompts/longform_multi_sections/longform_multi_sections_cip5_khansole.py

Prompt for methods/longform_multi_sections.py -- a single LLM call over the
full 7-day narrative that outputs the same 3-section structure
(CONCEPTS_MASTERED / CONCEPTS_STRUGGLING / RECENT_STATE) used by
methods/recursive_multi.py at each step.

Adapted VERBATIM from prompts/chunk_summary_multi/chunk_summary_multi_cip5_khansole.py
with two changes:
  - "Here is a window of a Code in Place student's coding activity..."
    becomes
    "Here is the past week of a Code in Place student's coding activity..."
  - Placeholder {chunk} renamed to {narrative} (matches single-call convention).

Purpose: ablation pairing with methods/recursive_multi.py. The diff
`recursive_multi - longform_multi_sections` isolates the value of the
recursive update step, holding the 3-section format constant. The diff
`longform_multi_sections - longform_conceptual` isolates the value of the
3-section structure, holding the recursion-vs-single-call axis constant.

Placeholder: {narrative}
"""


PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

Here is the past week of a Code in Place student's coding activity, including code snapshots from various assignments and page visits on the website:

{narrative}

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
What the student is actively engaged with in their most recent activity: what assignments they're touching, what error messages they're chasing, what their code currently looks like, what they tried most recently.

Output ONLY the three sections in that exact format. No preamble, no other headings. If you have no evidence for one section, write 'none observed' under that header and move on."""
