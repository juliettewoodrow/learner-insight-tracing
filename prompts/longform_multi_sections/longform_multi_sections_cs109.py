"""
prompts/longform_multi_sections/longform_multi_sections_cs109.py

Course-shared single-call 3-section prompt for cs109_* buckets.
Probability/statistics focus.

Adapted from chunk_summary_multi_cs109.py with "Here is a window of..."
-> "Here is the past week of..." and placeholder {chunk} -> {narrative}.

Placeholder: {narrative}
"""


PROMPT = """You are an expert teacher at Stanford University with years of experience teaching CS109 — Stanford's introduction to probability and statistics for computer scientists, taught with Python.

Here is the past week of a CS109 student's coding activity, including code snapshots from various pset questions and page visits on the course website:

{narrative}

Based on this activity, write a thorough THREE-PART knowledge-state summary of the student. There is no length cap on any section — be as detailed as the evidence warrants. Each section MUST appear with its exact section header, in the order shown.

=== CONCEPTS_MASTERED ===
Probability and statistics concepts the student has clearly demonstrated solid understanding of. Anchor each claim in code-level evidence. Examples of the right granularity: "correctly applies the law of total probability when conditioning over a partition", "uses scipy.stats.binom.pmf with correctly-identified n and p", "renormalizes a posterior after a Bayesian update", "distinguishes joint from conditional when setting up a sum". Be generous — if they did it correctly even once with no contradicting evidence, mark it mastered.

NOT what to put here: that they know Python syntax, that they can call library functions, that they iterate over a list correctly. We're capturing probability/statistics mastery, not Python skill.

=== CONCEPTS_STRUGGLING ===
Probability/statistics concepts where the student is making conceptual errors. Describe what the misconception IS, generalizable across pset questions. Examples: "confuses P(A|B) with P(A,B), conflating conditional probability with joint", "applies the binomial pmf without checking whether trials are actually independent", "treats a continuous density value as a probability rather than something that needs to be integrated".

Conceptual patterns that matter most in CS109:
- Confusing related quantities (P(A|B) vs P(A,B); marginal vs conditional; PDF vs CDF; bias vs variance)
- Wrong distribution choice (Binomial where Geometric fits; discrete tool on continuous problem)
- Bayesian inference errors (forgetting to renormalize posterior; mixing up priors and likelihoods)
- Independence / joint mistakes (assuming independence when correlated; summing where you should multiply)
- Sampling mistakes (wrong sampling primitive; biasing the sample; estimating from too few samples)
- Mathematical shortcuts that drop a factor or constant
- Misreading the problem (answering P(A) when asked for P(A|B))

NOT conceptual gaps: Python typos, wrong function names, off-by-one indexing, mis-parameterized library calls. The ONE exception: if the student clearly has the right probabilistic idea in comments/pseudo-code but cannot translate it into Python, that IS a conceptual signal worth flagging.

=== RECENT_STATE ===
What the student is actively engaged with in their most recent activity: which pset/questions they're touching, what conceptual blockers they're chasing, what their code currently looks like, what approach they tried most recently.

Output ONLY the three sections in that exact format. No preamble, no other headings. If you have no evidence for one section, write 'none observed' under that header and move on."""
