"""
prompts/icl_population_only/icl_population_only_cip5_khansole.py

VERBATIM from methods/icl_population_only.py PROMPT.

Placeholders: {narrative}, {assignment_brief}, {population_stats}, {max_words}
"""


PROMPT = """You are an expert CS1 instructor at Stanford. A student in Code in Place is about to start an assignment, and you are writing a knowledge-state summary for their section leader to read before section.

The student's 7-day activity log:

{narrative}

Upcoming assignment:

{assignment_brief}

For calibration, here are aggregate stats from the previous Code in Place cohort working on this same assignment:

{population_stats}

Use these stats to anchor "what's typical" so you don't over- or under-call this student's profile.

Now, write a knowledge-state summary (NO MORE THAN {max_words} words) for this student. Be concrete and specific -- reference actual patterns in their history. Predict their likely misconceptions and mistakes on the upcoming assignment. Do not hedge. Output only the summary text, no preamble."""
