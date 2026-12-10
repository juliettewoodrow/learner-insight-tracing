"""
prompts/chunk_summary_v2/chunk_summary_v2_cip5_khansole.py

V2 = no word limit. Used as the S_1 step in methods/recursive_chunk_v2.py.

Compared to chunk_summary_cip5_khansole.py:
  - "NO MORE THAN {max_words} words" -> "be thorough; no length cap"
  - Removed the {max_words} placeholder entirely

Keeping the cross-assignment / generalize-not-list framing -- that part of
the diagnostic still holds; the question this variant tests is whether the
150-word cap on every step is destroying recoverable information.

Placeholder: {chunk}  -- the chunk's text (header + events)
"""


PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

Here is a window of a Code in Place student's coding activity, including code snapshots from various assignments and page visits on the website:

{chunk}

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
