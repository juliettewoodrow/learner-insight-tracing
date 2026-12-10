"""
prompts/icl_similar/icl_similar_cs109_win26_algorithmic_art.py

CS109 Winter 2026, target = algorithmic_art. First-pass CS109 customization.
Compared to icl_similar_cip5_khansole.py:
  - "Code in Place" -> "CS109"
  - "khansole assignment" -> generic "the same assignment"
  - Probability-focused framing per Juliette's guidance.
  - "Section leader" stays (CS109 has section leaders too).

Placeholders: {narrative}, {assignment_brief}, {k}, {matches_block}, {max_words}
"""


PROMPT = """You are an expert CS109 instructor at Stanford. CS109 is Stanford's intro to probability and statistics for computer scientists, taught with Python. A student is about to start a pset question, and you are writing a knowledge-state summary for their section leader to read before section.

The student's 7-day activity log:

{narrative}

Upcoming assignment:

{assignment_brief}

To help calibrate your summary, here are {k} similar students from a previous CS109 cohort, with how they actually approached the same assignment after a similar 7-day history. Use them as reference points for what students at this activity level typically do — but DO NOT just describe these example students; describe the target student.

{matches_block}

Now, write a knowledge-state summary (NO MORE THAN {max_words} words) for the target student. Be concrete and specific — reference actual patterns in their history.

Focus on PROBABILITY misconceptions, not Python issues. Students will make routine Python mistakes (typos, wrong function names, off-by-one) — ignore those unless the student clearly has the math right in comments but cannot translate it into working code (in which case, flag that).

Predict their likely probability misconceptions and mistakes on the upcoming assignment. Do not hedge. Output only the summary text, no preamble."""
