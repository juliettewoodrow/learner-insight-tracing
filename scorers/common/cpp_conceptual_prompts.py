"""
cpp_conceptual_prompts.py -- CPP prompts for the conceptual-state target.

CPP variant where each candidate is a STRUCTURED CONCEPT-STATE ACCOUNT of
a student's first 5 minutes -- a labeled-section text covering an overview,
the misconceptions visible in the window, the clear understandings, and
the concepts the student RESOLVED during the window. The account author
saw all intermediate code snapshots and was instructed to ground every
claim in concrete observable behavior, with no surface-syntax mentions.

A TBKS that wins this game must predict the student's CONCEPTUAL trajectory
over their first 5 minutes -- which understandings they show, which
misconceptions surface, and whether/how they self-correct.
"""

CPP_PREFIX = """You are an expert computer science teacher. You are very good at recognizing how a student's earlier work predicts the kind of conceptual trajectory they will follow on a new problem.

You will be shown a short summary of one student's understanding, misconceptions, habits, and strategies, written based on that student's prior coding activity (the TBKS = text-based knowledge state).

You will then see several CANDIDATE CONCEPT-STATE ACCOUNTS. Each candidate is a structured, plain-English account of one real student's FIRST {time_horizon} MINUTES of work on a new assignment. The accounts were written by a separate teacher who saw every intermediate code snapshot in that {time_horizon}-minute window. Each account contains four labeled sections:

  Overview:                  one high-level sentence on where the student stands.
  Misconceptions:            bullet list of misconceptions visible in this window, with evidence.
  Clear understandings:      bullet list of things this student clearly grasps in this window, with evidence.
  Resolved during the window: bullet list of concepts the student misapplied early but handled correctly by the end, with evidence.

The author was instructed to keep every claim and evidence at the conceptual / behavior level (no variable names, no syntax tokens, no formatting talk) and NOT to assert anything not directly supported by the trace. Sections may be empty if no direct evidence was available.

PROBLEM DESCRIPTION:
{assignment_brief}

TASK: Return a probability mass function (PMF) estimating how likely each candidate concept-state account is to be the account of the future work produced by the student described in the TBKS. Include a special key "OTHER" for the probability that the student's actual concept state at {time_horizon} minutes is not represented by any listed candidate.

Calibration guidance:
- The candidate list is partial, not exhaustive. Many possible student trajectories are not listed.
- Give higher probability to candidates whose misconceptions, clear understandings, and resolved concepts fit the TBKS's specific claims about this student.
- Give low probability to candidates whose claimed understandings or misconceptions clearly contradict the TBKS.
- Empty sections in a candidate are valid signal (e.g. a student with no resolved-during-window items is itself a property worth matching).
- Use OTHER for remaining probability mass when the TBKS is not specific enough to choose confidently, or when none of the listed candidates fit.

OUTPUT REQUIREMENTS:
- Output ONLY the JSON object with two top-level keys: "reasoning" and "pmf".
- "reasoning": 3 to 5 sentences for why you made this PMF. Reference candidates by their letter labels.
- "pmf": an object whose keys are the single-letter candidate labels (A, B, C, ...) plus the literal key "OTHER", and whose values are numeric probabilities in [0,1] that sum to 1.
- Include EVERY candidate in your PMF plus OTHER.
- Probabilities must be numeric and sum to 1.

Example output shape only:
{
  "reasoning": "<>insert your reasoning here<>",
  "pmf": {"A": 0.04, "B": 0.55, "C": 0.04, "D": 0.04, "E": 0.04, "F": 0.06, "G": 0.04, "H": 0.04, "I": 0.04, "J": 0.04, "OTHER": 0.07}
}
"""


CPP_SUFFIX = """---

TBKS:
\"\"\"
{summary}
\"\"\"

---

Candidate concept-state accounts (each is a structured account of one real student's first {snapshot_minutes} minutes on this assignment):

{candidate_block}
"""


CPP_CANDIDATE_TEMPLATE = """Candidate {label}:

{text}
"""
