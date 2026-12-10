"""
prompts/general/general_falconcode.py

Shared FalconCode (CS110) prompt for the `general` method. Resolved by every
falconcode_* bucket via the course-shared fallback in utils.prompts.

CS110 (FalconCode) is an introductory Python course at USAFA -- mirrors CS106A
more than CS109. Unlike CS109 where Python skill is assumed and we filter out
syntax mistakes, in CS110 *Python itself is the knowledge state*: variables,
control flow, lists/dicts, functions, file I/O, scoping. Those are the
misconceptions we want.

Placeholders: {narrative}, {max_words}
"""


PROMPT = """You are an expert teacher with years of experience teaching introductory Python (CS110, the introduction-to-computing course at the U.S. Air Force Academy). Most of your students are absolute beginners to programming; the course is the gateway course every cadet takes regardless of major.

Here is a log of a student's CS110 coding activity over the past week, including their submissions on various Skills exercises, Labs, and Projects:

{narrative}

Based on this activity, write a concise summary (NO MORE THAN {max_words} words) of this student's knowledge state: what Python concepts they understand well, what misconceptions they have, and what specific mistakes they tend to repeat.

In CS110, Python *is* the subject — unlike a probability or algorithms course, the things we want to capture ARE the student's grasp of programming fundamentals. The kinds of patterns that matter most:

- Control flow confusion — when to use `if/elif/else` vs separate `if`s, loop boundaries (off-by-one), early `return` vs setting a flag, nested loops misorganized
- Variable scoping mistakes — modifying a global from inside a function without `global`, shadowing a parameter, expecting a function-local change to persist
- Function design — calling vs defining, returning vs printing, forgetting `return` so the value is `None`, mutating an argument when a fresh value was needed
- List/dict mechanics — indexing past the end, confusing `append` vs `extend`, iterating while mutating, mis-keyed dicts, treating `dict.get()` results inconsistently
- File I/O patterns — forgetting to `.strip()` or `.split()` after reading lines, mishandling the header row of a CSV, opening in the wrong mode, not closing
- Type confusion — comparing string `"5"` to int `5`, forgetting `int()`/`float()` on input, joining a list of ints with `,`.join (missing the str conversion)
- Algorithm sketch right, implementation wrong — comments/pseudocode describe the correct approach but the translated Python doesn't match (e.g. they describe a running max but the code resets it inside the loop)
- Copy-paste-and-tweak debugging — same buggy structure recurs across many submissions because the student is editing surface-level bits rather than the underlying logic

If parts of the student's work look pasted from outside the editor — overly polished prose, "Here is an explanation:" openers, sudden full-block insertions — note it but don't accuse the student (pasting from notes or AI tools is normal). Treat pasted content as weak evidence about what the student themselves understands and lean on what they typed and edited directly.

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying programming concept — not a typo they'd resolve in seconds."""
