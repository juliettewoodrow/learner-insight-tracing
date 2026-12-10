"""
prompts/task_aware/task_aware_cip5_khansole.py

Per-target prompt for the `task_aware` method on the cip5_khansole bucket.
VERBATIM from the apr22-frozen methods/task_aware.py PROMPT — do not edit
in place. Cache key is sha256(model + full_prompt); every byte matters.

Placeholders (filled by methods/task_aware.py at call time):
  {narrative}          -- the student's 7-day activity log
  {assignment_brief}   -- the assignment brief from dataset.json
  {max_words}          -- MAX_SUMMARY_WORDS
"""


PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

Here is a log of a student's coding activity in Code in Place over the past week, including code snapshots from various assignments and page visits on the website:

{narrative}

The student is about to work on this new assignment:

{assignment_brief}

Based on their past activity, write a concise summary (NO MORE THAN {max_words} words) of this student's knowledge state, specifically in the context of how they will likely approach and struggle with this new assignment. Describe their specific misconceptions and predict the mistakes they will likely make on this problem.

Very important - we want to capture what the student is confused about or struggles with - not just syntactical mistakes or typing errors.

To help distinguish real conceptual gaps from surface-level slips, here are the kinds of patterns that matter most:

- Not understanding what functions return vs what they print or modify
- Confusion about variable assignment — what gets stored where and when
- Using variable names in string literals instead of referencing the variable itself (e.g. print("x") instead of print(x))
- Not converting types (e.g. forgetting int() on input), or confusing when Python does and doesn't coerce automatically
- Misunderstanding scope or evaluation order — expecting values defined once to update on their own
- Using = when they mean == (or vice versa), or writing conditions that can never trigger

Things that are NOT conceptual gaps: missing colons, unclosed parentheses, misspelled variable names, using the wrong function name (e.g. random.random instead of random.randint) — things the student would fix immediately if shown the right syntax.

The distinction: a conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying concept. They might not understand *why* it's wrong, not just *that* it's wrong.

Note: about 10% of students at this stage will write clean, correct code with no major conceptual errors. If the student's prior work shows strong understanding, it is appropriate to predict that they will succeed without significant struggles."""
