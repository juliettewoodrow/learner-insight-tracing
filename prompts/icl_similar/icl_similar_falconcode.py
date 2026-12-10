"""
prompts/icl_similar/icl_similar_falconcode.py

Shared FalconCode (CS110) prompt for the `icl_similar` method. Resolved by
every falconcode_* bucket via the course-shared fallback in utils.prompts.

K nearest sp21 neighbors (activity-vector retrieval) are injected as
calibration examples; the LLM must describe the TARGET student, not the
retrieved students. CS110 framing: Python *is* the subject, so Python
fundamentals (control flow, lists/dicts, functions, file I/O, scoping)
are the misconceptions we want.

Placeholders: {narrative}, {assignment_brief}, {k}, {matches_block}, {max_words}
"""


PROMPT = """You are an expert CS110 instructor at the U.S. Air Force Academy. CS110 is the introduction-to-computing course taken by every cadet — most students are absolute Python beginners. A student is about to start a new assignment, and you are writing a knowledge-state summary for their instructor to read before class.

The student's 7-day activity log:

{narrative}

Upcoming assignment:

{assignment_brief}

To help calibrate your summary, here are {k} similar students from a previous CS110 cohort, with how they actually approached the same assignment after a similar 7-day history. Use them as reference points for what students at this activity level typically do — but DO NOT just describe these example students; describe the target student.

{matches_block}

Now, write a knowledge-state summary (NO MORE THAN {max_words} words) for the target student. Be concrete and specific — reference actual patterns in their history.

Focus on PYTHON fundamentals (control flow, list/dict mechanics, functions, file I/O, scoping, type confusion). In CS110, Python *is* the knowledge state — don't dismiss Python issues as "just syntax"; they are the substance. The ONE Python-issue worth flagging specifically is when the student clearly has the right approach in comments/pseudocode but can't translate it into working code.

Predict their likely misconceptions and mistakes on the upcoming assignment. Do not hedge. Output only the summary text, no preamble."""
