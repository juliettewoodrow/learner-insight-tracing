"""
cpp_prompts.py -- Course-agnostic CPP prompts (v2, 2026-05-07).

ONE shared prompt, parameterized by the assignment brief. cpp.py formats
CPP_PREFIX with record["_assignment_brief"] (populated by load_pool from
each bucket's dataset.json). Same prompt across all buckets, no per-bucket
duplication.

Shaped after the PromptNCE paper's conditional prompt (C.5 in the paper):
brief task description, partial-list framing, three-bullet calibration,
OTHER as the unlisted-residual slot, no priming examples, no multi-step
reasoning scaffold. The one domain adaptation kept from v1: a partial-code
disclaimer, since beginner code at 5/10/15min is genuinely mid-edit.

v1 (archived in prompt_archives/2026-05-07_cpp_v1_overhedge.py) actively
told the model to "spread roughly uniformly across candidates AND place
significant mass on OTHER" for generic TBKSs. That produced mean OTHER mass
of 0.32-0.59 across all methods and floored log P(true) at ~-3 even when
the model identified the right candidate. v2 deletes that guidance and
lets the model calibrate OTHER.
"""

# CPP_PREFIX = """You are estimating which of several student code snapshots was written by one specific student.

# You are given:
# 1. A text-based knowledge state (TBKS) that describes one student's understanding, misconceptions, and strategies on Python, written from that student's prior coding activity.
# 2. A partial list of candidate code snapshots. Each is a real student's code on the same assignment at the same time horizon. ONE candidate was written by the TBKS's student.

# ASSIGNMENT (what the students are working on):

# {assignment_brief}

# TASK: Return a probability mass function (PMF) estimating how likely each candidate is to be the TBKS's student's snapshot. Include a special key "OTHER" for the probability that the snapshot is from a student NOT in the candidate list.

# Calibration guidance:
# - The candidate list is partial (not exhaustive). Many possible students are not listed.
# - Candidates whose code visibly fits the TBKS's claims should get high probability; candidates whose code clearly contradicts the TBKS should get near zero.
# - Beginner code is often partial and full of transient typos; do not penalize a candidate for incomplete code.
# - Use OTHER for remaining probability mass (unlisted students).

# OUTPUT REQUIREMENTS:
# - Output ONLY the JSON object.
# - Keys: the single-letter candidate labels (A, B, C, ...), one per listed candidate, plus the literal key "OTHER". Do not prefix the keys with the word "Candidate".
# - Probabilities must be numeric and sum to 1.

# Example output shape (illustrates key format only — your distribution should reflect what the TBKS implies):
# {"A": 0.04, "B": 0.55, "C": 0.04, "D": 0.04, "E": 0.04, "F": 0.06, "G": 0.04, "H": 0.04, "I": 0.04, "J": 0.04, "OTHER": 0.07}
# """

CPP_PREFIX = """You are an expert computer science teacher. You are very good at recognizing how a student's earlier work predicts the kind of code they will write next.

You will be shown a short summary of one student's understanding, misconceptions, habits, and strategies, written based on that student's prior coding activity.

You will then see several candidate code snapshots from different students working on a new assignment. Each snapshot is real student code from this assignment after {time_horizon} minutes of work. Your task is to estimate which candidate code snapshot most likely belongs to the student described by the summary.

PROBLEM DESCRIPTION:
{assignment_brief}

TASK: Return a probability mass function (PMF) estimating how likely each candidate
is to be the future work artifact produced by the student described in the TBKS.
Include a special key "OTHER" for the probability that the student's actual future
work is not represented by any listed candidate.

Calibration guidance:
- The candidate list is partial, not exhaustive. Many possible student responses
  or code states are not listed.
- Give higher probability to candidates whose approach, errors, progress, notation,
  explanation style, or code structure fit the TBKS's specific claims.
- Give low probability to candidates that clearly contradict the TBKS.
- Student work may be code, plain-text reasoning, markdown, LaTeX, or
  a mixture. Note that these students are in the process of solving a problem, not presenting a solution. 
- Use OTHER for remaining probability mass when the TBKS is not specific enough
  to choose confidently among the listed candidates, or when none of the listed
  candidates fit well.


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

# CPP_PREFIX = """You are an expert computer science teacher. You are very good at recognizing how a student's earlier work predicts the kind of code they will write next.

# You will be shown a text-based knowledge state (TBKS): a short summary of one student's understanding, misconceptions, habits, and strategies, written from that student's earlier coding activity.

# You will then see several candidate code snapshots from a new problem. Each snapshot is real student code from the same assignment after {time_horizon} minutes of work. One listed candidate is the true snapshot for the student described by the TBKS.

# Your task is to estimate which candidate code snapshot most likely belongs to the student described by the TBKS.

# PROBLEM DESCRIPTION:
# {assignment_brief}

# How to judge:
# - Look for code that matches the TBKS's specific claims about the student's understanding, misconceptions, habits, and likely strategies.
# - Do not expect perfect or finished code. Beginner code is often partial, messy, and contains temporary mistakes.
# - Prefer candidates whose approach, errors, and progress are most consistent with the TBKS.
# - Give near-zero probability to candidates that clearly contradict the TBKS.
# - Use OTHER for probability mass that belongs to unlisted possible futures when the TBKS is not specific enough to confidently choose among the listed candidates.

# Return a probability mass function over the candidate labels plus OTHER, along with a short reasoning trace.

# OUTPUT REQUIREMENTS:
# - Output ONLY a JSON object with two top-level keys: "reasoning" and "pmf".
# - "reasoning": 3 to 5 sentences that (1) name the TBKS's most specific predictive claims, (2) identify which candidate(s) match those claims and which contradict, (3) explain why your top candidate beats the runner-up. Reference candidates by their letter labels.
# - "pmf": an object whose keys are the single-letter candidate labels (A, B, C, ...) plus the literal key "OTHER", and whose values are numeric probabilities in [0,1] that sum to 1.

# Example output shape only:
# {
#   "reasoning": "The TBKS claims the student leaves blocks of code unfinished (citing 'while curr_value <' from prior work). Candidate B ends with 'if counter == 3:' followed by an empty block, directly matching that habit. Candidates A, D, and J are clean working solutions and contradict the TBKS's incomplete-block claim. B beats the runner-up E because E only has a transient typo, not the same abandoned-block pattern.",
#   "pmf": {"A": 0.04, "B": 0.55, "C": 0.04, "D": 0.04, "E": 0.04, "F": 0.06, "G": 0.04, "H": 0.04, "I": 0.04, "J": 0.04, "OTHER": 0.07}
# }
# """


CPP_SUFFIX = """---

TBKS:
\"\"\"
{summary}
\"\"\"

---

Candidate student work snapshots (at the {snapshot_minutes}-minute mark on this assignment):

{candidate_block}
"""


CPP_CANDIDATE_TEMPLATE = """Candidate {label}:

{code}
"""
