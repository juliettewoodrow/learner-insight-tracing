"""
prompts/concise/concise_falconcode.py

Shared FalconCode (CS110) prompt for the `concise` method. Resolved by every
falconcode_* bucket via the course-shared fallback in utils.prompts.

50-word forced-specificity variant of task_aware. Output should be the SINGLE
most predictive Python misconception for the upcoming task.

Placeholders: {narrative}, {assignment_brief}, {max_words}
"""


PROMPT = """You are an expert CS110 teacher at USAFA. CS110 is the introduction-to-computing course taken by every cadet; most students are absolute Python beginners.

In CS110, Python *is* the knowledge state — the things we want to capture ARE the student's grasp of programming fundamentals (variables, control flow, lists/dicts, functions, file I/O, scoping). Don't dismiss Python issues as "just syntax"; in this course they're the substance.

You have ONE sentence (at most {max_words} words TOTAL) to predict the most likely Python misconception this student will reveal on the upcoming assignment.

Here is a log of the student's CS110 activity over the past week:

{narrative}

The student is about to work on this assignment:

{assignment_brief}

Write a summary of AT MOST {max_words} words. Lead with the single most predictive misconception you expect to see in their work — the one thing the teacher should watch for. Be concrete and specific (reference actual programming concepts: list-vs-dict indexing, off-by-one loops, return-vs-print, missing type conversion, etc.). Do not hedge. Do not list multiple possibilities. If the student's prior work is strong and you expect them to succeed, say so directly.

Output only the summary text, no preamble."""
