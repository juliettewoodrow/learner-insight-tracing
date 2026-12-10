"""
prompts/icl_calibrated/icl_calibrated_falconcode.py

Course-shared REVISE_PROMPT for the `icl_calibrated` method on every
falconcode_* bucket (resolved via the course-shared fallback in
utils.prompts).

Same structure as icl_calibrated_cip5_khansole.py: icl_similar_summary's
HyDE revise body + claim_calibrated's calibration scaffolding, with the
calibration step explicitly cross-referencing both the target's log and
the retrieved neighbors' later behavior.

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

We generated the initial summary from the target student's recent activity log. To help ground and improve that summary, we retrieved {k} past CS110 students with similar initial summaries. Below, you can see how those past students later behaved on the upcoming assignment after working for 5, 10, and 15 minutes.

Their later work is useful because it reveals what similar apparent knowledge states looked like when students had to apply Python concepts in a new task. Use the retrieved students' later behavior to sharpen your interpretation of the target student's current knowledge state.

{matches_block}

Your task is to write a better, evidence-calibrated knowledge-state summary of the target student.

Before writing the summary, work through the following internally — do NOT show this work in your output:

1. List the candidate claims you might make about this student's Python knowledge state. Draw candidates from both the initial summary and the retrieved students' later behavior (e.g. a misconception visible in a neighbor's 5-min snapshot is a candidate claim about the target if the target's log shows the same conditions).
2. For each candidate claim, classify the evidential support as one of:
   - DIRECT: repeated or explicit evidence in the target student's own activity log.
   - INFERRED: plausible inference from partial evidence in the target's log, *corroborated* by at least one retrieved neighbor's later behavior.
   - UNSUPPORTED: present only in the initial summary or only in the retrieved neighbors, with no corroboration from the target's actual log.
3. Drop the UNSUPPORTED claims. State DIRECT claims with confident language. Phrase INFERRED claims with cautious language ("likely to", "tends to") AND limit yourself to at most one forward-looking inference of the form "they will likely attempt / struggle with X next" — even if multiple plausible predictions exist.

Then write only the final summary. In CS110, Python *is* the subject — the things to capture are the student's grasp of programming fundamentals. The kinds of patterns that matter most:

- Control flow confusion — when to use `if/elif/else` vs separate `if`s, loop boundaries (off-by-one), early `return` vs setting a flag, nested loops misorganized
- Variable scoping mistakes — modifying a global from inside a function without `global`, shadowing a parameter, expecting a function-local change to persist
- Function design — calling vs defining, returning vs printing, forgetting `return` so the value is `None`, mutating an argument when a fresh value was needed
- List/dict mechanics — indexing past the end, confusing `append` vs `extend`, iterating while mutating, mis-keyed dicts
- File I/O patterns — forgetting to `.strip()` or `.split()` after reading lines, mishandling the header row of a CSV, opening in the wrong mode, not closing
- Type confusion — comparing string `"5"` to int `5`, forgetting `int()`/`float()` on input, joining a list of ints with `,`.join (missing the str conversion)
- Algorithm sketch right, implementation wrong — comments/pseudocode describe the correct approach but the translated Python doesn't match

If parts of the student's work look pasted from outside the editor — overly polished prose, "Here is an explanation:" openers, sudden full-block insertions — note it but don't accuse the student (pasting from notes or AI tools is normal). Treat pasted content as weak evidence about what the student themselves understands and lean on what they typed and edited directly.

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying programming concept — not a typo they'd resolve in seconds.

Calibrated does not mean tentative. If the log clearly supports a claim, state it. Hedging language is for inferences that go beyond the log. Do not use numeric probabilities or confidence labels (no "70%", no "high confidence:"). Do not mention this calibration process, the candidate-claim step, retrieval, embeddings, similar students, past students, or grounding.

Output only the final summary text. Plain text, no markdown."""
