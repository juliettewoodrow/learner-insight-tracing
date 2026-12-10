"""
prompts/icl_similar_summary/icl_similar_summary_cip5_khansole.py

VERBATIM from methods/icl_similar_summary.py REVISE_PROMPT.

Placeholders: {narrative}, {draft_summary}, {k}, {matches_block}
"""


REVISE_PROMPT = """You are an expert CS1 teacher at Stanford with decades of experience teaching CS1 (intro to programming). Your task is to write a text-based knowledge-state summary of this student that will be shown to a teacher before they work with this student. The context is the course Code in Place.

Code in Place (CIP) is a free online 6-week introduction to Python course offered each spring, modeled on Stanford's CS106A. Students work through Python assignments and meet weekly on Zoom in small sections led by volunteer Section Leaders (SLs). Most students are adult beginners with no prior programming experience; English is often a second language. Weeks 1-2 are Karel the robot (control flow, function decomposition). Weeks 3-4 are console Python (variables, input, print, typecasting). Weeks 5-6 are graphics + lists/dicts. The student below is in the middle of week 4, so they have been exposed to console Python topics but not graphics/lists/dicts.

Target student's 7-day activity log:

{narrative}

Initial summary generated from the target student's activity log:

\"\"\"
{draft_summary}
\"\"\"

Your task is to write a better knowledge-state summary for the target student.

We generated the initial summary from the target student's recent activity log. To help ground and improve that summary, we retrieved {k} past students with similar initial summaries. Below, you can see how those past students later behaved on the khansole assignment after working for 5, 10, and 15 minutes.

Their later work is useful because it reveals what similar apparent knowledge states looked like when students had to apply console-Python skills in a new task. Use the retrieved students' later behavior to sharpen your interpretation of the target student's current knowledge state.

Write a summary of what the target student currently seems to understand, what remains fragile, and what recurring mistakes or misconceptions are likely important.

{matches_block}

Requirements:
- Describe the target student only.
- Focus on stable skills, misconceptions, and recurring behavior patterns.
- Use the initial summary as interpretation, not as text to edit.
- Use the retrieved students' later behavior as grounding, not as examples to describe.
- Do not mention retrieval, embeddings, similar students, past students, or grounding in the final output.
- Do not hedge unless the evidence is genuinely mixed.
- Output only the summary text. Plain text, no markdown."""
