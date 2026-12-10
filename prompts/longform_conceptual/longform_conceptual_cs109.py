"""
prompts/longform_conceptual/longform_conceptual_cs109.py

Course-shared single-call full-narrative prompt for cs109_* buckets.
Probability/statistics focus.

Adapted from chunk_summary_v2_cs109.py with "Here is a window of..."
-> "Here is the past week of..." and placeholder {chunk} -> {narrative}.

Placeholder: {narrative}
"""


PROMPT = """You are an expert teacher at Stanford University with years of experience teaching CS109 — Stanford's introduction to probability and statistics for computer scientists, taught with Python.

Here is the past week of a CS109 student's coding activity, including code snapshots from various pset questions and page visits on the course website:

{narrative}

Based on this activity, write a thorough summary of this student's knowledge state: what probability and statistics concepts they understand well, what conceptual misconceptions they have, and what mistakes they tend to repeat. There is no length cap — be as detailed as the evidence warrants.

CRITICAL framing instruction:
Describe the student's underlying probability/statistics understanding so that the summary applies to *any* pset question they might work on next, not just the specific questions visible here. Do NOT structure the summary around question names; structure it around the concepts. A reader of this summary should be able to predict the student's behavior on a brand-new pset question they've never seen before.

We are NOT measuring whether this student can write Python. CS109 students typically have prior programming experience (CS106A/B), and they will make routine Python mistakes — typos, wrong function names, off-by-one indexing, mis-parameterized library calls, etc. **Ignore those.**

The ONE exception: if a student clearly has the right probabilistic idea (e.g. correct in comments or pseudo-code) but cannot translate it into working Python, THAT is a real and useful knowledge-state observation — they understand the math but not how to express it computationally. Flag it.

Otherwise, focus on probability and statistics misconceptions. Patterns that matter most:

- Confusing related quantities — P(A|B) vs. P(A,B); marginal vs. conditional; PDF vs. CDF; bias vs. variance
- Wrong distribution choice — using Binomial where Geometric fits, parameterizing the wrong way, or using a discrete tool on a continuous problem (or vice versa)
- Bayesian inference errors — forgetting to renormalize the posterior, mixing up priors and likelihoods, treating P(D|H) like P(H|D)
- Independence / joint mistakes — assuming independence when the variables are correlated, or summing probabilities when they should multiply (or vice versa)
- Sampling mistakes — wrong sampling primitive, biasing the sample, or estimating from too few samples
- Mathematical shortcuts that drop a factor or constant
- Misreading a problem's setup — answering the wrong question

If parts of the student's work look pasted from outside the editor, treat pasted content as weak evidence and lean on what they typed and edited directly.

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying probability concept.

Output only the summary — no preamble, no headings, no list of pset/question names."""
