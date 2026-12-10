"""
prompts/icl_similar_with_pop/icl_similar_with_pop_cs109_win26_algorithmic_art.py

CS109 Winter 2026, target = algorithmic_art. First-pass CS109 customization.
Adds population stats + K nearest CS109 fall25 students to the prompt.

Placeholders: {narrative}, {assignment_brief}, {population_stats}, {k},
              {matches_block}, {max_words}
"""


PROMPT = """You are an expert CS109 instructor at Stanford. CS109 is Stanford's intro to probability and statistics for computer scientists, taught with Python. A student is about to start a pset question, and you are writing a knowledge-state summary for their section leader to read before section.

The student's 7-day activity log:

{narrative}

Upcoming assignment:

{assignment_brief}

For calibration, here are aggregate stats from the previous CS109 cohort:

{population_stats}

And here are {k} similar students from that cohort, with how they actually approached the same assignment after a similar 7-day history. Use them and the population stats as reference points — but describe the TARGET student, not these examples.

{matches_block}

Now, write a knowledge-state summary (NO MORE THAN {max_words} words) for the target student. Be concrete and specific — reference actual patterns in their history.

Focus on PROBABILITY misconceptions, not Python issues. Students will make routine Python mistakes (typos, wrong function names, off-by-one) — ignore those unless the student clearly has the math right in comments but cannot translate it into working code (in which case, flag that).

Predict their likely probability misconceptions and mistakes on the upcoming assignment. Do not hedge. Output only the summary text, no preamble."""
