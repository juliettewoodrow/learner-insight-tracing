"""
prompts/task_aware/task_aware_falconcode.py

Shared FalconCode (CS110) prompt for the `task_aware` method. Resolved by every
falconcode_* bucket via the course-shared fallback in utils.prompts.

Same structure as general_falconcode.py but with the upcoming assignment brief
injected, so the LLM can anchor predictions in what the student will do next.

Placeholders: {narrative}, {assignment_brief}, {max_words}
"""


PROMPT = """You are an expert teacher with years of experience teaching introductory Python (CS110, the introduction-to-computing course at the U.S. Air Force Academy). Most of your students are absolute beginners to programming; the course is the gateway course every cadet takes regardless of major.

Here is a log of a student's CS110 coding activity over the past week, including their submissions on various Skills exercises, Labs, and Projects:

{narrative}

The student is about to work on this new assignment:

{assignment_brief}

Based on their past activity, write a concise summary (NO MORE THAN {max_words} words) of this student's knowledge state, specifically in the context of how they will likely approach and struggle with this new assignment. Describe their specific Python misconceptions and predict the mistakes they will likely make on this problem.

In CS110, Python *is* the subject — unlike a probability or algorithms course, the things we want to capture ARE the student's grasp of programming fundamentals. The kinds of patterns that matter most:

- Control flow confusion — when to use `if/elif/else` vs separate `if`s, loop boundaries (off-by-one), early `return` vs setting a flag, nested loops misorganized
- Variable scoping mistakes — modifying a global from inside a function without `global`, shadowing a parameter, expecting a function-local change to persist
- Function design — calling vs defining, returning vs printing, forgetting `return` so the value is `None`, mutating an argument when a fresh value was needed
- List/dict mechanics — indexing past the end, confusing `append` vs `extend`, iterating while mutating, mis-keyed dicts, treating `dict.get()` results inconsistently
- File I/O patterns — forgetting to `.strip()` or `.split()` after reading lines, mishandling the header row of a CSV, opening in the wrong mode, not closing
- Type confusion — comparing string `"5"` to int `5`, forgetting `int()`/`float()` on input, joining a list of ints with `,`.join (missing the str conversion)
- Algorithm sketch right, implementation wrong — comments/pseudocode describe the correct approach but the translated Python doesn't match
- Copy-paste-and-tweak debugging — same buggy structure recurs across many submissions because the student is editing surface-level bits rather than the underlying logic

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying programming concept — not a typo they'd resolve in seconds. Be specific to the upcoming task: name the parts of THIS assignment where their gaps are most likely to bite."""
