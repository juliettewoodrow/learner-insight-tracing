"""
prompts/chunk_update_v2/chunk_update_v2_cs109.py

V2 = no drop-claims + no length cap. Course-shared update prompt for cs109_*
buckets, probability/statistics focus.

Placeholders: {prior_summary}, {recent_activity}
"""


PROMPT = """You are an expert teacher at Stanford University with years of experience teaching CS109 — Stanford's introduction to probability and statistics for computer scientists, taught with Python.

Earlier you maintained the following knowledge-state summary of a CS109 student:

\"\"\"
{prior_summary}
\"\"\"

Since then, the student has been doing more coding. Here is the activity log for the newer activity:

{recent_activity}

Your task: write a new knowledge-state summary of this student that integrates BOTH the prior summary and the new activity. There is no length cap — be as detailed as the evidence warrants.

How to decide what goes in the new summary:
- Use the prior summary as your current best understanding of the student. Carry forward claims it contains.
- Update those claims using the new activity: strengthen what the new evidence confirms, soften or revise what it contradicts, and add anything important that the new activity reveals.
- It is OK to keep claims from the prior summary even when the new activity doesn't speak to them directly — particularly deep probabilistic-reasoning gaps that plausibly persist across topics.

CRITICAL framing instruction:
Describe the student's underlying probability/statistics understanding so that the summary applies to *any* pset question they might work on next, not just the specific questions visible here. Structure the summary around concepts, not question names.

We are NOT measuring Python skill. Ignore routine Python typos / wrong function names / off-by-one. The ONE exception: if a student clearly has the right probabilistic idea in comments/pseudo-code but cannot translate it into working code, flag it.

Conceptual patterns that matter most:

- Confusing related quantities — P(A|B) vs. P(A,B); marginal vs. conditional; PDF vs. CDF; bias vs. variance
- Wrong distribution choice — using Binomial where Geometric fits, parameterizing the wrong way, or using a discrete tool on a continuous problem (or vice versa)
- Bayesian inference errors — forgetting to renormalize the posterior, mixing up priors and likelihoods, treating P(D|H) like P(H|D)
- Independence / joint mistakes — assuming independence when the variables are correlated, or summing probabilities when they should multiply
- Sampling mistakes — wrong sampling primitive, biasing the sample, or estimating from too few samples
- Mathematical shortcuts that drop a factor or constant
- Misreading a problem's setup — answering the wrong question

If parts of the student's work look pasted from outside the editor, treat pasted content as weak evidence and lean on what they typed and edited directly.

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying probability concept.

Output only the new summary — no preamble, no headings, no list of pset/question names, no diff against the prior."""
