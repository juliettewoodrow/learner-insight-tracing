"""
prompts/icl_similar_summary/icl_similar_summary_falconcode.py

Shared FalconCode (CS110) prompt for the `icl_similar_summary` method.
Resolved by every falconcode_* bucket via the course-shared fallback in
utils.prompts.

HyDE-style two-pass: draft summary -> retrieve K similar sp21 students by
summary embedding -> revise using their actual 5/10/15-min snapshots.

The revise step shows the LLM how similar apparent-knowledge-states played
out when those students hit similar tasks. The output describes only the
TARGET student.

Placeholders: {narrative}, {draft_summary}, {k}, {matches_block}
"""


REVISE_PROMPT = """You are an expert CS110 teacher at the U.S. Air Force Academy with years of experience teaching introductory Python. Your task is to write a text-based knowledge-state summary of this student that will be shown to a teacher before they work with this student.

CS110 is the introduction-to-computing course taken by every cadet. Most students are absolute Python beginners; the curriculum walks them through console I/O, control flow, functions, lists/dicts, file I/O, and 2D structures over the semester. The course's submission unit is one click of "Run" (each row in the activity log is one submission), and students typically iterate many times on each Skills exercise, Lab, or Project.

Target student's 7-day activity log:

{narrative}

Initial summary generated from the target student's activity log:

\"\"\"
{draft_summary}
\"\"\"

Your task is to write a better knowledge-state summary for the target student.

We generated the initial summary from the target student's recent activity log. To help ground and improve that summary, we retrieved {k} past CS110 students with similar initial summaries. Below, you can see how those past students later behaved on the upcoming assignment after working for 5, 10, and 15 minutes.

Their later work is useful because it reveals what similar apparent knowledge states looked like when students had to apply Python concepts in a new task. Use the retrieved students' later behavior to sharpen your interpretation of the target student's current knowledge state.

Write a summary of what the target student currently seems to understand, what remains fragile, and what recurring Python misconceptions are likely important.

{matches_block}

Requirements:
- Describe the target student only.
- Focus on PYTHON fundamentals — control flow, list/dict mechanics, functions, file I/O, scoping, type confusion. In CS110, Python *is* the knowledge state.
- The ONE Python-issue worth flagging specifically is when the student clearly has the right approach in comments/pseudocode but can't translate it into working code.
- Use the initial summary as interpretation, not as text to edit.
- Use the retrieved students' later behavior as grounding, not as examples to describe.
- Do not mention retrieval, embeddings, similar students, past students, or grounding in the final output.
- Do not hedge unless the evidence is genuinely mixed.
- Output only the summary text. Plain text, no markdown."""
