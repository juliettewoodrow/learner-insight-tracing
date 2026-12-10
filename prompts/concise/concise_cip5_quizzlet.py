"""
prompts/concise/concise_cip5_khansole.py

Per-target prompt for the `concise` method on the cip5_khansole bucket.
VERBATIM from methods/concise.py PROMPT.

Placeholders (filled by methods/concise.py at call time):
  {narrative}, {assignment_brief}, {max_words}
"""


PROMPT = """You are an expert CS1 instructor. You have ONE sentence (at most {max_words} words TOTAL) to predict how a Code in Place student will struggle on an upcoming Python assignment.

Here is a log of the student's activity over the past week:

{narrative}

The student is about to work on this assignment:

{assignment_brief}

Write a summary of AT MOST {max_words} words. Lead with the single most predictive misconception you expect to see in their code on this assignment — the one thing a teacher should watch for. Be concrete and specific (reference actual Python constructs). Do not hedge. Do not list multiple possibilities. If the student's prior work is strong and you expect them to succeed, say so directly.

Output only the summary text, no preamble."""
