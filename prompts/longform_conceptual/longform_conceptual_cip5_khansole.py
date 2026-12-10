"""
prompts/longform_conceptual/longform_conceptual_cip5_khansole.py

Prompt for methods/longform_conceptual.py -- a single LLM call over the full
7-day narrative.

Adapted VERBATIM from prompts/chunk_summary_v2/chunk_summary_v2_cip5_khansole.py
(the per-step prompt used inside recursive_chunk_v2's 4-call chain), with one
wording change:

    "Here is a window of a Code in Place student's coding activity, ..."
    becomes
    "Here is the past week of a Code in Place student's coding activity, ..."

The placeholder also changes from {chunk} to {narrative} to match the
single-call convention used by general.py / general_chunk_prompt.py.

Differences from prompts/general/general_cip5_khansole.py:
  1. No "NO MORE THAN {max_words} words" cap.
  2. NEW "CRITICAL framing instruction" paragraph: tells the model to describe
     concepts not assignments, and to write so the summary predicts behavior
     on brand-new assignments.
  3. Explicit "Output only the summary -- no preamble, no headings, no list
     of assignment names." final instruction.
  4. Minor: "thorough summary" / "programming concepts" wording vs general's
     "concise summary" / "what they understand well".

The purpose of this method is to ablate "recursive update step" away from
"longer, conceptually-framed prompt": running this AND recursive_chunk_v2 on
the same students lets us see what the chain adds on top of the prompt.

Placeholder: {narrative}
"""


PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

Here is the past week of a Code in Place student's coding activity, including code snapshots from various assignments and page visits on the website:

{narrative}

Based on this activity, write a thorough summary of this student's knowledge state: what programming concepts they understand well, what conceptual misconceptions they have, and what mistakes they tend to repeat. There is no length cap — be as detailed as the evidence warrants.

CRITICAL framing instruction:
Describe the student's underlying programming-concept understanding so that the summary applies to *any* assignment they might work on next, not just the specific assignments visible here. Do NOT structure the summary around assignment names (e.g. "in nsideddice, they did X"); structure it around the concepts (e.g. "they confuse function definition with variable assignment, demonstrated when they tried to..."). A reader of this summary should be able to predict the student's behavior on a brand-new assignment they've never seen before.

Be specific and concrete in *how* a misconception manifests, but generalizable in *what* the misconception is.

Focus on misconceptions and recurring mistakes; those are most predictive of future behavior. Very important: capture what the student is confused about *conceptually*, not syntactical mistakes or typing errors.

The kinds of patterns that matter most:

- Not understanding what functions return vs what they print or modify
- Confusion about variable assignment — what gets stored where and when
- Using variable names in string literals instead of referencing the variable itself (e.g. print("x") instead of print(x))
- Not converting types (e.g. forgetting int() on input), or confusing when Python does and doesn't coerce automatically
- Misunderstanding scope or evaluation order — expecting values defined once to update on their own
- Using = when they mean == (or vice versa), or writing conditions that can never trigger

Things that are NOT conceptual gaps: missing colons, unclosed parentheses, misspelled variable names, wrong function names (e.g. random.random instead of random.randint) — things the student would fix immediately if shown the right syntax.

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying concept.

About 10% of students at this stage will write clean, correct code with no major conceptual errors. If this student's work shows strong understanding, it is appropriate to predict that they will succeed without significant struggles.

Output only the summary — no preamble, no headings, no list of assignment names."""
