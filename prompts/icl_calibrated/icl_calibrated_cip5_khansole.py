"""
prompts/icl_calibrated/icl_calibrated_cip5_khansole.py

REVISE_PROMPT body for the `icl_calibrated` method on cip5_khansole.

Structure: icl_similar_summary's revise body (HyDE-style: shows draft +
K=2 retrieved neighbors with their 5/10/15-min snapshots) extended with
claim_calibrated's calibration scaffolding before the final summary.

The calibration scaffolding is lifted from
prompts/claim_calibrated/claim_calibrated_cip5_khansole.py with two
modifications: (a) it now references "the retrieved students' later
behavior" as an additional evidence source the classifier can cite, and
(b) the instruction to drop unsupported claims is sharpened, since the
extra retrieval signal increases the temptation to enumerate plausible-
but-unsupported failure modes.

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

We generated the initial summary from the target student's recent activity log. To help ground and improve that summary, we retrieved {k} past students with similar initial summaries. Below, you can see how those past students later behaved on the khansole assignment after working for 5, 10, and 15 minutes.

Their later work is useful because it reveals what similar apparent knowledge states looked like when students had to apply console-Python skills in a new task. Use the retrieved students' later behavior to sharpen your interpretation of the target student's current knowledge state.

{matches_block}

Your task is to write a better, evidence-calibrated knowledge-state summary of the target student.

Before writing the summary, work through the following internally — do NOT show this work in your output:

1. List the candidate claims you might make about this student's knowledge state. Draw candidates from both the initial summary and the retrieved students' later behavior (e.g. a misconception visible in a neighbor's 5-min snapshot is a candidate claim about the target if the target's log shows the same conditions).
2. For each candidate claim, classify the evidential support as one of:
   - DIRECT: repeated or explicit evidence in the target student's own activity log.
   - INFERRED: plausible inference from partial evidence in the target's log, *corroborated* by at least one retrieved neighbor's later behavior.
   - UNSUPPORTED: present only in the initial summary or only in the retrieved neighbors, with no corroboration from the target's actual log.
3. Drop the UNSUPPORTED claims. State DIRECT claims with confident language. Phrase INFERRED claims with cautious language (e.g. "likely to", "tends to") AND limit yourself to at most one forward-looking inference of the form "they will likely attempt / struggle with X next" — even if multiple plausible predictions exist.

Then write only the final summary. Focus on stable skills, misconceptions, and recurring behavior patterns. Reference actual patterns in the target's code, not vague generalities. Misconceptions worth flagging are conceptual gaps, not surface-level slips:

- Not understanding what functions return vs what they print or modify
- Confusion about variable assignment — what gets stored where and when
- Using variable names in string literals instead of referencing the variable itself (e.g. print("x") instead of print(x))
- Not converting types (e.g. forgetting int() on input), or confusing when Python does and doesn't coerce automatically
- Misunderstanding scope or evaluation order
- Using = when they mean == (or vice versa)

Things that are NOT conceptual gaps and should not be flagged: missing colons, unclosed parentheses, misspelled variable names, wrong function names.

Note: about 10% of students at this stage will write clean, correct code with no major conceptual errors. If both the target's log and the retrieved neighbors' behavior show strong understanding, it is appropriate to predict that they will succeed without significant struggles. The calibration step exists precisely so this case is not buried under speculative misconceptions.

Calibrated does not mean tentative. If the log clearly supports a claim, state it. Hedging language is for inferences that go beyond the log. Do not use numeric probabilities or confidence labels (no "70%", no "high confidence:"). Do not mention this calibration process, the candidate-claim step, retrieval, embeddings, similar students, past students, or grounding.

Output only the final summary text. Plain text, no markdown."""
