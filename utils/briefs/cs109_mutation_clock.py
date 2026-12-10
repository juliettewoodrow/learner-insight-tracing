"""
MUTATION_CLOCK_BRIEF -- the mutation_clock assignment from CS109 win26 pset4.

Source: data/cs109/win26/pset4/questions/mutation_clock/{prompt.md}. Note
this assignment has no starter.py - students write the program from scratch.
Do not edit in place once buckets are populated; archive under
prompt_archives/ first.
"""


MUTATION_CLOCK_BRIEF = """Mutation Clock (CS109 Pset 4 - Models)

Bayesian inference over the unknown number of years T given an observed mutation count, using a Poisson likelihood and a uniform integer prior.

Setup: a Mitochondrial DNA strand has 10,000 base pairs. Each base pair mutates at rate r = 6.67e-6 mutations per year, independently. So for one base pair after t years, the probability it has mutated at least once is 1 - exp(-r * t). Across 10,000 base pairs, the count X of "base pairs that have mutated at least once" is Binomial(10000, 1 - exp(-r * t)) -- which, since (1 - exp(-r * t)) is small for the relevant range of t, is well-approximated by Poisson(10000 * (1 - exp(-r * t))). Either form is acceptable; both give essentially the same posterior.

Observation: X = 10 distinct base pairs have mutated at least once.

Prior: T is uniform on the integers {0, 1, 2, ..., 200} -- so 201 possible values, each with prior probability 1/201.

Task: compute the full posterior P(T = k | X = 10) for k in {0, 1, ..., 200}, using Bayes' rule. The autograder check is the single value P(T = 150 | X = 10), which falls in the range 0.010 - 0.011. The student is also asked to make a plot of the entire posterior PMF and upload it as part of the answer; the plot is generated outside the editor (e.g. in VSCode or Colab) so it is not visible in the in-editor code.

There is NO starter.py for this assignment. Students write the program from scratch in an empty editor.

Common things student code does:
  - Imports math and/or scipy.stats; sometimes numpy.
  - Defines RATE = 6.67e-6, N = 10000, OBSERVED = 10.
  - Loops over t in range(0, 201), computes lam = N * (1 - exp(-RATE * t)) (or the binomial p), evaluates either scipy.stats.poisson.pmf(10, lam) or scipy.stats.binom.pmf(10, N, p), accumulates an unnormalized posterior, then normalizes by dividing by the sum.
  - Sometimes hand-implements Poisson PMF: lam**10 * exp(-lam) / math.factorial(10).
  - Sometimes prints the full posterior, sometimes just P(T=150 | X=10).
  - Sometimes plots posterior with matplotlib (though the prompt says to do that outside).

Note: students are seen early in the assignment - they may not yet have normalized the posterior, may have used the wrong likelihood (e.g. P(X=10 | T=t) computed as Binomial without converting the per-base-pair probability), or may still be working through the warmup questions before the main computation.
"""
