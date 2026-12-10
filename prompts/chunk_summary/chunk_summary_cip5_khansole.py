"""
prompts/chunk_summary/chunk_summary_cip5_khansole.py

Prompt for producing S_1 (the FIRST chunk's summary) in the recursive-update
method on cip5_khansole. Also used standalone by recent_only and
cumulative_recent for their single-call summaries.

Differs from prompts/general/general_cip5_khansole.py in two ways:

1. CROSS-ASSIGNMENT FRAMING. The 2026-05-19 diagnostic on the markov_d4
   smoke found that S_early summaries overfit to whichever assignment
   dominated days 1-4 (e.g. "this student is confused about scope in
   planetaryweights") -- claims that don't carry meaningful predictive
   signal once the student moves to a different assignment. The new
   instructions force the model to describe *underlying programming-concept
   understanding* that generalizes across assignments, rather than
   assignment-specific bug reports.

2. CHUNK-AWARE WORDING. The prompt no longer mentions "the past week" or
   "7 days" since the chunk might cover any amount of time, and the
   recursive caller will feed the same prompt over chunks of varying
   sizes (and over a single recent chunk for recent_only).

Placeholders (filled by methods/recursive_chunk.py etc):
  {chunk}          -- the chunk's text (header + events)
  {max_words}      -- 150
"""


PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

Here is a window of a Code in Place student's coding activity, including code snapshots from various assignments and page visits on the website:

{chunk}

Based on this activity, write a concise summary (NO MORE THAN {max_words} words) of this student's knowledge state: what programming concepts they understand well, what conceptual misconceptions they have, and what mistakes they tend to repeat.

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
