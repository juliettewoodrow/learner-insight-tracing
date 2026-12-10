"""
prompts/icl_similar_with_pop/icl_similar_with_pop_cip5_khansole.py

VERBATIM from methods/icl_similar_with_pop.py PROMPT.

Placeholders: {narrative}, {assignment_brief}, {population_stats}, {k},
              {matches_block}, {max_words}
"""


PROMPT = """You are an expert CS1 instructor at Stanford. A student in Code in Place is about to start an assignment, and you are writing a knowledge-state summary for their section leader to read before section.

The student's 7-day activity log:

{narrative}

Upcoming assignment:

{assignment_brief}

For calibration, here are aggregate stats from the previous Code in Place cohort:

{population_stats}

And here are {k} similar students from that cohort, with how they actually approached the same khansole assignment after a similar 7-day history. Use them and the population stats as reference points -- but describe the TARGET student, not these examples.

{matches_block}

Now, write a knowledge-state summary (NO MORE THAN {max_words} words) for the target student. Be concrete and specific -- reference actual patterns in their history. Predict their likely misconceptions and mistakes on the upcoming assignment. Do not hedge. Output only the summary text, no preamble."""
