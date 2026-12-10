"""
prompts/general_v2/general_v2_cip5_khansole.py

Per-target prompt for the `general_v2` method on the cip5_khansole bucket.
VERBATIM from methods/general_v2.py PROMPT.

Placeholders (filled by methods/general_v2.py):
  {course_context}  -- prose block from utils.course_context (CIP_CONTEXT here)
  {narrative}, {max_words}
"""


PROMPT = """You are an expert computer science teacher at Stanford University with years of experience teaching CS1 (introductory Python).

{course_context}

Here is a log of a student's coding activity in Code in Place over the past week, including code snapshots from various assignments and page visits on the website:

{narrative}

Based on this activity, write a concise summary (NO MORE THAN {max_words} words) of this student's knowledge state: what they understand well, what misconceptions they have, and what specific mistakes they tend to make.

Be specific and concrete — reference actual patterns you see in their code, not vague generalities. Focus on misconceptions and recurring mistakes, since those are the most predictive of future behavior.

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

Note: about 10% of students at this stage will write clean, correct code with no major conceptual errors. If the student's prior work shows strong understanding, it is appropriate to predict that they will succeed without significant struggles. Please write in plain text and don't try to do any markdown formatting etc. It will make it harder for other teachers to read."""
