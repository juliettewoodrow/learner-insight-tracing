"""
prompts/icl_similar/icl_similar_cip5_khansole.py

VERBATIM from methods/icl_similar.py PROMPT.

Placeholders: {narrative}, {assignment_brief}, {k}, {matches_block}, {max_words}
"""


PROMPT = """You are an expert CS1 instructor at Stanford. A student in Code in Place is about to start an assignment, and you are writing a knowledge-state summary for their section leader to read before section.

The student's 7-day activity log:

{narrative}

Upcoming assignment:

{assignment_brief}

To help calibrate your summary, here are {k} similar students from a previous Code in Place cohort, with how they actually approached the same khansole assignment after a similar 7-day history. Use them as reference points for what students at this activity level typically do -- but DO NOT just describe these example students; describe the target student.

{matches_block}

Now, write a knowledge-state summary (NO MORE THAN {max_words} words) for the target student. Be concrete and specific -- reference actual patterns in their history. Predict their likely misconceptions and mistakes on the upcoming assignment. Do not hedge. Output only the summary text, no preamble."""
