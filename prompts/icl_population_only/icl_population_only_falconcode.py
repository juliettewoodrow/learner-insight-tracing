"""
prompts/icl_population_only/icl_population_only_falconcode.py

Shared FalconCode (CS110) prompt for the `icl_population_only` method.
Resolved by every falconcode_* bucket via the course-shared fallback in
utils.prompts.

Population stats only (no per-student example retrievals).

Placeholders: {narrative}, {assignment_brief}, {population_stats}, {max_words}
"""


PROMPT = """You are an expert CS110 instructor at the U.S. Air Force Academy. CS110 is the introduction-to-computing course taken by every cadet — most students are absolute Python beginners. A student is about to start a new assignment, and you are writing a knowledge-state summary for their instructor to read before class.

The student's 7-day activity log:

{narrative}

Upcoming assignment:

{assignment_brief}

For calibration, here are aggregate stats from the previous CS110 cohort working on this same assignment:

{population_stats}

Use these stats to anchor "what's typical" so you don't over- or under-call this student's profile.

Now, write a knowledge-state summary (NO MORE THAN {max_words} words) for this student. Be concrete and specific — reference actual patterns in their history.

Focus on PYTHON fundamentals (control flow, list/dict mechanics, functions, file I/O, scoping, type confusion). In CS110, Python *is* the knowledge state — don't dismiss Python issues as "just syntax"; they are the substance. The ONE Python-issue worth flagging specifically is when the student clearly has the right approach in comments/pseudocode but can't translate it into working code.

Predict their likely misconceptions and mistakes on the upcoming assignment. Do not hedge. Output only the summary text, no preamble."""
