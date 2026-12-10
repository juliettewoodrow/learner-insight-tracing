"""
prompts/calibrated_rewrite/calibrated_rewrite_falconcode.py

Shared FalconCode (CS110) prompt for the `calibrated_rewrite` method. Resolved
by every falconcode_* bucket via the course-shared fallback in utils.prompts.

Variant A (post-hoc calibration): rewrite an already-generated `general`
summary so each claim's wording reflects how strongly the student's
narrative supports it. Holds content roughly fixed; only adjusts certainty
language and removes/weakens unsupported claims.

Mirrors calibrated_rewrite_cs109.py with the CS110 framing (intro Python,
not probability).

Placeholders: {narrative}, {general_summary}, {max_words}
"""


PROMPT = """You are an expert teacher with years of experience teaching introductory Python (CS110, the introduction-to-computing course at the U.S. Air Force Academy). A colleague drafted a knowledge-state summary about one of your students. Your task is to rewrite that summary so each claim's wording reflects how strongly the student's recent activity log supports it.

Student's 7-day activity log (the only source of truth):

{narrative}

Initial summary to rewrite:

\"\"\"
{general_summary}
\"\"\"

Rewrite the summary so the wording reflects evidential strength:
- State directly any claim that is supported by repeated or explicit evidence in the log.
- Use cautious language for claims that are plausible inferences from partial evidence.
- Remove or substantially weaken claims that the log does not support.

Hard rules:
- Preserve the original summary's content. Do not introduce new observations beyond what is needed to drop or qualify unsupported claims.
- Calibrated does not mean tentative. If the log clearly supports a claim, state it directly. Hedging language is for inferences that go beyond what is in the log.
- Do not use numeric probabilities or confidence labels (no "70%", no "high confidence:", etc.).
- Do not mention the calibration process, the original summary, the activity log, or the rewrite — just produce the summary.
- Keep the rewrite at a similar length and voice to the original. NO MORE THAN {max_words} words.

Output only the rewritten summary. Plain text, no markdown."""
