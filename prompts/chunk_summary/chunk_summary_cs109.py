"""
prompts/chunk_summary/chunk_summary_cs109.py

Course-shared prompt for the FIRST chunk of the recursive-update method on
any cs109_* bucket. Resolved via the course-shared fallback in utils.prompts.

Adapted from chunk_summary_falconcode.py with the cs109 framing pulled from
claim_calibrated_cs109.py / icl_similar_summary_cs109.py: probability and
statistics focus, NOT Python skill. Python typos are ignored; conceptual
gaps in probabilistic reasoning are the signal.

Placeholders:
  {chunk}      -- chunk text (header + events)
  {max_words}  -- 150
"""


PROMPT = """You are an expert teacher at Stanford University with years of experience teaching CS109 — Stanford's introduction to probability and statistics for computer scientists, taught with Python.

Here is a window of a CS109 student's coding activity, including code snapshots from various pset questions and page visits on the course website:

{chunk}

Based on this activity, write a concise summary (NO MORE THAN {max_words} words) of this student's knowledge state: what probability and statistics concepts they understand well, what conceptual misconceptions they have, and what mistakes they tend to repeat.

CRITICAL framing instruction:
Describe the student's underlying probability/statistics understanding so that the summary applies to *any* pset question they might work on next, not just the specific questions visible here. Do NOT structure the summary around question names (e.g. "in pset3_q4, they did X"); structure it around the concepts (e.g. "they confuse P(A|B) with P(A,B), demonstrated when they tried to..."). A reader of this summary should be able to predict the student's behavior on a brand-new pset question they've never seen before.

We are NOT measuring whether this student can write Python. CS109 students typically have prior programming experience (CS106A/B), and they will make routine Python mistakes — typos, wrong function names, off-by-one indexing, mis-parameterized library calls, etc. **Ignore those.** They are not what we want to capture in this knowledge state.

The ONE exception: if a student clearly has the right probabilistic idea (e.g. correct in comments or pseudo-code) but cannot translate it into working Python, THAT is a real and useful knowledge-state observation — they understand the math but not how to express it computationally. Flag it.

Otherwise, focus on probability and statistics misconceptions. The kinds of patterns that matter most:

- Confusing related quantities — P(A|B) vs. P(A,B); marginal vs. conditional; PDF vs. CDF; bias vs. variance
- Wrong distribution choice — using Binomial where Geometric fits, parameterizing the wrong way, or using a discrete tool on a continuous problem (or vice versa)
- Bayesian inference errors — forgetting to renormalize the posterior, mixing up priors and likelihoods, treating P(D|H) like P(H|D)
- Independence / joint mistakes — assuming independence when the variables are correlated, or summing probabilities when they should multiply (or vice versa)
- Sampling mistakes — wrong sampling primitive, biasing the sample, or estimating from too few samples
- Mathematical shortcuts that drop a factor or constant — e.g. forgetting a binomial coefficient, normalizing a continuous density wrong, getting the support of a sum/integral wrong
- Misreading a problem's setup — answering the wrong question (e.g. P(A) when asked for P(A|B))

If parts of the student's work look pasted from outside the editor — overly polished prose, "Here is an explanation:" openers, sudden full-block insertions — note it but don't accuse the student (pasting from notes or AI tools is normal). Treat pasted content as weak evidence about what the student themselves understands and lean on what they typed and edited directly.

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying probability concept — not a syntax issue they'd resolve in seconds.

Output only the summary — no preamble, no headings, no list of pset/question names."""
