"""
prompts/icl_calibrated/icl_calibrated_cs109.py

Course-shared REVISE_PROMPT for the `icl_calibrated` method on every cs109_*
bucket. Probability/statistics focus.

Combines the HyDE revise structure of icl_similar_summary_cs109.py with the
calibration scaffolding of claim_calibrated_cs109.py, so the model uses
retrieved neighbor evidence as one of the supports for HIGH/INFERRED/
UNSUPPORTED claim classification.

Placeholders: {narrative}, {draft_summary}, {k}, {matches_block}
"""


REVISE_PROMPT = """You are an expert CS109 teacher at Stanford with decades of experience teaching probability and statistics. Your task is to write a text-based knowledge-state summary of this student that will be shown to a teacher (typically the student's section leader) before they work with this student.

CS109 is Stanford's intro to probability and statistics for computer scientists, taught with Python. The course is structured around 7 problem sets — counting/probability axioms, discrete random variables, continuous random variables and inference, Bayesian models, computational probability and MLE warmups, information theory and machine learning, and finally logistic / linear regression. Most students have prior CS background (CS106A/B); the focus is probabilistic reasoning, not learning to code.

Target student's 7-day activity log:

{narrative}

Initial summary generated from the target student's activity log:

\"\"\"
{draft_summary}
\"\"\"

We generated the initial summary from the target student's recent activity log. To help ground and improve that summary, we retrieved {k} past CS109 students with similar initial summaries. Below, you can see how those past students later behaved on the upcoming assignment after working for 5, 10, and 15 minutes.

Their later work is useful because it reveals what similar apparent knowledge states looked like when students had to apply CS109 probability concepts in a new task. Use the retrieved students' later behavior to sharpen your interpretation of the target student's current knowledge state.

{matches_block}

Your task is to write a better, evidence-calibrated knowledge-state summary of the target student.

Before writing the summary, work through the following internally — do NOT show this work in your output:

1. List the candidate claims you might make about this student's probability/statistics knowledge state. Draw candidates from both the initial summary and the retrieved students' later behavior (e.g. a misconception visible in a neighbor's 5-min snapshot is a candidate claim about the target if the target's log shows the same conditions).
2. For each candidate claim, classify the evidential support as one of:
   - DIRECT: repeated or explicit evidence in the target student's own activity log.
   - INFERRED: plausible inference from partial evidence in the target's log, *corroborated* by at least one retrieved neighbor's later behavior.
   - UNSUPPORTED: present only in the initial summary or only in the retrieved neighbors, with no corroboration from the target's actual log.
3. Drop the UNSUPPORTED claims. State DIRECT claims with confident language. Phrase INFERRED claims with cautious language ("likely to", "tends to") AND limit yourself to at most one forward-looking inference of the form "they will likely attempt / struggle with X next" — even if multiple plausible predictions exist.

Then write only the final summary, focused on PROBABILITY misconceptions, NOT Python skill. Students will make routine Python mistakes (typos, wrong function names, off-by-one); ignore those unless the student has the math right in comments but cannot translate it into code (in which case, flag that).

Conceptual patterns worth flagging:

- Confusing related quantities — P(A|B) vs. P(A,B); marginal vs. conditional; PDF vs. CDF; bias vs. variance
- Wrong distribution choice — using Binomial where Geometric fits, parameterizing the wrong way, or using a discrete tool on a continuous problem
- Bayesian inference errors — forgetting to renormalize the posterior, mixing up priors and likelihoods, treating P(D|H) like P(H|D)
- Independence / joint mistakes — assuming independence when the variables are correlated, or summing where you should multiply
- Sampling mistakes — wrong sampling primitive, biasing the sample, or estimating from too few samples
- Mathematical shortcuts that drop a factor or constant
- Misreading a problem's setup — answering the wrong question

A conceptual gap is something the student wouldn't know how to fix even if you pointed it out, because they're still grappling with the underlying probability concept — not a syntax issue they'd resolve in seconds.

Calibrated does not mean tentative. If the log clearly supports a claim, state it. Hedging language is for inferences that go beyond the log. Do not use numeric probabilities or confidence labels (no "70%", no "high confidence:"). Do not mention this calibration process, the candidate-claim step, retrieval, embeddings, similar students, past students, or grounding.

Output only the final summary text. Plain text, no markdown."""
