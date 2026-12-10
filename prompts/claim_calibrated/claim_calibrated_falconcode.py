"""
prompts/claim_calibrated/claim_calibrated_falconcode.py

Shared FalconCode (CS110) prompt for the `claim_calibrated` method. Resolved
by every falconcode_* bucket via the course-shared fallback in utils.prompts.

Variant B (integrated calibration): generate a knowledge-state summary
through an evidence-sensitive claim-selection process. The model is
instructed to internally decompose candidate claims, judge each one's
evidential support, then write only the final calibrated summary.

Mirrors general_falconcode.py + the calibration scaffolding from
claim_calibrated_cs109.py, but the framing is intro-Python (CS110) rather
than probability (CS109).

Placeholders: {narrative}, {max_words}
"""


PROMPT = """You are an expert teacher with years of experience teaching introductory Python (CS110, the introduction-to-computing course at the U.S. Air Force Academy). Most of your students are absolute beginners to programming.

Here is a log of a student's CS110 coding activity over the past week:

{narrative}

Based on this activity, write a concise summary (NO MORE THAN {max_words} words) of this student's knowledge state: what Python concepts they understand well, what misconceptions they have, and what specific mistakes they tend to repeat.

In CS110, Python *is* the subject — the things we want to capture ARE the student's grasp of programming fundamentals. The kinds of patterns that matter most:

- Control flow confusion — when to use `if/elif/else` vs separate `if`s, loop boundaries (off-by-one), early `return` vs setting a flag, nested loops misorganized
- Variable scoping mistakes — modifying a global from inside a function without `global`, shadowing a parameter, expecting a function-local change to persist
- Function design — calling vs defining, returning vs printing, forgetting `return` so the value is `None`, mutating an argument when a fresh value was needed
- List/dict mechanics — indexing past the end, confusing `append` vs `extend`, iterating while mutating, mis-keyed dicts, treating `dict.get()` results inconsistently
- File I/O patterns — forgetting to `.strip()` or `.split()` after reading lines, mishandling the header row of a CSV, opening in the wrong mode, not closing
- Type confusion — comparing string `"5"` to int `5`, forgetting `int()`/`float()` on input, joining a list of ints with `,`.join (missing the str conversion)
- Algorithm sketch right, implementation wrong — comments/pseudocode describe the correct approach but the translated Python doesn't match

If parts of the student's work look pasted from outside the editor — overly polished prose, "Here is an explanation:" openers, sudden full-block insertions — note it but don't accuse the student (pasting from notes or AI tools is normal). Treat pasted content as weak evidence about what the student themselves understands and lean on what they typed and edited directly.

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying programming concept — not a typo they'd resolve in seconds.

Before you write the summary, work through the following internally — do NOT show this work in your output:

1. List the candidate claims you might make about this student's Python knowledge state.
2. For each candidate claim, decide whether it is (a) directly supported by repeated or explicit evidence in the log, (b) a plausible inference from partial evidence, or (c) not supported.
3. Drop the unsupported claims. State the directly-supported claims with confident language. Phrase the plausible inferences with cautious language.

Then write only the final summary, with the following calibration:
- State directly any claim that is supported by repeated or explicit evidence.
- Use cautious language for plausible inferences from partial evidence.
- Do not assert claims the log does not support.

Calibrated does not mean tentative. If the log clearly supports a claim, state it. Hedging language is for inferences that go beyond what is in the log. Do not use numeric probabilities or confidence labels (no "70%", no "high confidence:", etc.). Do not mention this calibration process or the candidate-claim step.

Output only the final summary. Plain text, no markdown."""
