"""
WHATS_RANDOM_BRIEF -- the whats_random assignment from CS109 win26 pset2.

Source: data/cs109/win26/pset2/questions/whats_random/{prompt.md, starter.py}.
Do not edit in place once buckets are populated; archive under prompt_archives/
first.
"""


WHATS_RANDOM_BRIEF = """What's Random? (CS109 Pset 2 - Discrete Random Variables)

The student is given two sequences of 300 "coin flips" each (H or T). One sequence is true independent fair-coin flips; the other was typed by a person trying to seem random. The task is to argue, with probabilities computed from the data, which sequence is the truly random one. Both sequences happen to have 148 heads, so simply counting heads is not enough to decide.

Hints given in the prompt: under a fair coin, head counts follow a Binomial and run lengths (of all H, all T, or both) follow a Geometric. PMFs carry more information than any single summary statistic, so students are expected to compute and compare distributions, not just means.

Format of the deliverable: a short written argument (under 300 words) identifying which sequence the student claims is truly random, supported by computed probabilities. Figures (e.g. histograms of run lengths) are optional. The "code" the autograder sees is whatever the student typed in the editor while reasoning through the problem; this assignment is unusual in that the actual graded artifact is the prose argument, not a numeric answer. Many students therefore use the editor as a scratch pad: counting heads, building a list of run lengths, computing the empirical PMF of run lengths and comparing to a Geometric, sometimes plotting a histogram, sometimes computing a binomial p-value. There is no required function signature.

Common things student code does:
  - Iterate over the two sequence strings counting H/T, runs, or transition counts.
  - Compute mean run length or the PMF of run lengths and compare to Geometric(0.5) probabilities or expected counts.
  - Compute a chi-squared-style statistic comparing observed run-length counts to expected.
  - Use scipy.stats (binomial, geometric) or numpy to compare.
  - Call print() repeatedly with intermediate values; the printed output is what the student references in the prose answer.

Note: students are seen early in the assignment - they may have only computed head counts so far, or may be in the middle of building a run-length histogram, or may not yet have decided which sequence to argue for.

The starter is:
    sequence_1 = 'TTHHTHTTHTTTHTTTHTTTHTTHTHHTHHTHTHHTTTHHTHTHTTHTHHTTHTHHTHTTTHHTTHHTTHHHTHHTHTTHTHTTHHTHHHTTHTHTTTHHTTHTHTHTHTHTTHTHTHHHTTHTHTHHTHHHTHTHTTHTTHHTHTHTHTTHHTTHTHTTHHHTHTHTHTTHTTHHTTHTHHTHHHTTHHTHTTHTHTHTHTHTHTHHHTHTHTHTHHTHHTHTHTTHTTTHHTHTTTHTHHTHHHHTTTHHTHTHTHTHHHTTHHTHTTTHTHHTHTHTHHTHTTHTTHTHHTHTHTTT'

    sequence_2 = 'HTHHHTHTTHHTTTTTTTTHHHTTTHHTTTTHHTTHHHTTHTHTTTTTTHTHTTTTHHHHTHTHTTHTTTHTTHTTTTHTHHTHHHHTTTTTHHHHTHHHTTTTHTHTTHHHHTHHHHHHHHTTHHTHHTHHHHHHHTTHTHTTTHHTTTTHTHHTTHTTHTHTHTTHHHHHTTHTTTHTHTHHTTTTHTTTTTHHTHTHHHHTTTTHTHHHTHHTHTHTHTHHHTHTTHHHTHHHHHHTHHHTHTTTHHHTTTHHTHTTHHTHHHTHTTHTTHTTTHHTHTHTTTTHTHTHTTHTHTHT'

    def main():
        pass

    if __name__ == '__main__':
        main()
"""
