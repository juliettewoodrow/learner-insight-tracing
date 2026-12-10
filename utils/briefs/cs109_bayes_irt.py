"""
BAYES_IRT_BRIEF -- the bayes_irt assignment from CS109 win26 pset4.

Source: data/cs109/win26/pset4/questions/bayes_irt/{prompt.md, starter.py}.
Do not edit in place once buckets are populated; archive under prompt_archives/
first.
"""


BAYES_IRT_BRIEF = """Bayes IRT (CS109 Pset 4 - Models)

Implement Bayesian inference over a chess player's puzzle ability using Item Response Theory. The student writes update_belief(prior, observation) which returns the posterior PMF over ability A in {0, 1, ..., 100} after observing a single puzzle attempt.

Representation:
  prior     -- dict mapping each integer a in [0, 100] to P(A = a)
  posterior -- dict with the SAME keys, where posterior[a] = P(A = a | Y = y)
  observation -- dict with two keys:
      "difficulty" -- integer in [0, 100]; treat as a constant, not a random variable
      "correct"    -- boolean. True means the student got the puzzle right (Y = 1); False means Y = 0.

Likelihood: P(Y = 1 | A = a) is given by the helper p_correct_given_ability(ability, difficulty). The starter implementation uses a guess-and-slip variant of IRT: p_know = sigmoid(0.25 * (ability - difficulty)); P(Y=1|A) = p_know * (1 - 0.08) + (1 - p_know) * 0.05. Students should NOT re-derive this; they call the helper.

Bayes step: posterior(a) proportional to P(Y = y | A = a) * prior(a). The student must (a) compute the unnormalized weight for each a in 0..100, (b) sum them to get the marginal P(Y=y), (c) normalize so the posterior is a valid PMF over the same 101 keys.

Testing: each "Run" calls update_belief with the same prior but a different observation. The grader plots the student's posterior next to the true posterior; the student is marked correct as soon as the L1 distance is zero.

Note: students are seen early in the assignment - they may have written the loop over abilities but not yet normalized, or may have flipped the likelihood for the correct == False branch, or may have returned the prior unchanged.

The starter is:
    import math

    def update_belief(prior, observation):
        # TODO: your code here
        return prior

    #################################################
    # Helper Functions!
    #################################################

    def p_correct_given_ability(ability, difficulty):
        \"\"\"
        This uses item response theory to model the chance that a
        patient with a given ability will correctly solve a chess
        puzzle
        \"\"\"
        p_guess = 0.05
        p_slip = 0.08
        scaling = 0.25
        p_know_answer = sigmoid(scaling * (ability - difficulty))
        return p_know_answer * (1 - p_slip) + (1 - p_know_answer) * p_guess

    def sigmoid(x):
        # https://en.wikipedia.org/wiki/Sigmoid_function
        return 1 / (1 + math.exp(-x))
"""
