"""
WEB_MD_BRIEF -- the web_md assignment from CS109 win26 pset4.

Verbatim source: data/cs109/win26/pset4/questions/web_md/{prompt.md, starter.py},
image-reference markdown stripped. Do not edit in place once buckets are
populated; archive under prompt_archives/ first.
"""


WEB_MD_BRIEF = """Web MD: Lyme vs. Flu (CS109 Pset 4 - Models)

Implement Rejection Sampling on a 10-variable Bayesian network to infer the probability that someone has Lyme disease and the probability that they have the Flu, given any observation of the other random variables in the model.

Background: Lyme disease is a bacterial infection caused by tick bites. Primary symptom is a rash, but not everyone develops one. Most people do have a fever and a headache. Lyme is one of the most commonly misdiagnosed diseases because its symptoms overlap with the Flu.

Model structure (10 binary random variables):
  Risk factors (root): Tick bite, Stress
  Diseases: Lyme (depends on Stress + Tick), Flu (depends on Stress)
  Symptoms: Fever, Rash, Tired, Cough, Runny Nose, Headache (each depends on Lyme + Flu)

The student program reads the constant OBSERVATION (a dict {var: 0|1, ...}) and prints two probabilities: P(Lyme = 1 | OBSERVATION) and P(Flu = 1 | OBSERVATION). The autograded check uses OBSERVATION = {fever: 1, tick: 1, cough: 0} and validates P(Lyme = 1 | fever=1, tick=1, cough=0) (acceptable range 0.200-0.225) using rejection sampling with 100000 samples. The code must work for any input observation, not just that one.

Note that P(Lyme | obs) and P(Flu | obs) often will NOT sum to 1 - it is possible to have neither, or both.

Root probabilities (note: not general population stats - most people only check for lyme if they had tick exposure):
  Tick ~ Bernoulli(0.85)
  Stress ~ Bernoulli(0.95)

Conditional probabilities for non-root nodes are given as Python functions in the starter (p_lyme, p_flu, p_tired, p_fever, p_cough, p_runny_nose, p_headache, p_rash). The Bayes-net assumption: P(joint assignment) = product of P(each var | parents).

To run rejection sampling, the student must (a) sample from the joint by traversing the network in topological order, (b) reject samples inconsistent with OBSERVATION, (c) compute the empirical probability of Lyme = 1 (and Flu = 1) among accepted samples.

Note: students are seen early in the assignment - they may have implemented the joint sampler but not yet rejection sampling, or implemented rejection sampling for one query but not made it observation-general.

The starter is:
    import numpy as np

    # rejection sampling n
    N_SAMPLES = 100000

    # conditioned events
    OBSERVATION = {
        \"fever\":1,
        \"tick\":1,
        \"cough\":0
    }

    def main():
        print('Put your code here!')
        print(bernoulli(0.6))

    def bernoulli(p):
        # returns 1 with probability p, else 0
        return 1 if np.random.uniform() < p else 0

    ####################################################
    # Probabilistic model
    ####################################################

    def p_lyme(stress, tick_bite):
        # P(Lyme = 1 | Stress = stress, Tick = tick_byte)
        if stress == 1 and tick_bite == 1: return 0.075
        if stress == 1 and tick_bite == 0: return 0.00001
        if stress == 0 and tick_bite == 1: return 0.025
        if stress == 0 and tick_bite == 0: return 0.00001

    def p_flu(stress):
        # P(Flu = 1 | Stress = stress)
        if stress == 1: return 0.50
        if stress == 0: return 0.45

    def p_tired(lyme, flu):
        if lyme == 1 and flu == 1: return 0.99
        if lyme == 1 and flu == 0: return 0.92
        if lyme == 0 and flu == 1: return 0.80
        if lyme == 0 and flu == 0: return 0.5

    def p_fever(lyme, flu):
        if lyme == 1 and flu == 1: return 0.98
        if lyme == 1 and flu == 0: return 0.70
        if lyme == 0 and flu == 1: return 0.60
        if lyme == 0 and flu == 0: return 0.02

    def p_cough(lyme, flu):
        if lyme == 1 and flu == 1: return 0.85
        if lyme == 1 and flu == 0: return 0.55
        if lyme == 0 and flu == 1: return 0.8
        if lyme == 0 and flu == 0: return 0.45

    def p_runny_nose(lyme, flu):
        if lyme == 1 and flu == 1: return 0.98
        if lyme == 1 and flu == 0: return 0.15
        if lyme == 0 and flu == 1: return 0.92
        if lyme == 0 and flu == 0: return 0.10

    def p_headache(lyme, flu):
        if lyme == 1 and flu == 1: return 0.99
        if lyme == 1 and flu == 0: return 0.87
        if lyme == 0 and flu == 1: return 0.92
        if lyme == 0 and flu == 0: return 0.08

    def p_rash(lyme, flu):
        if lyme == 1 and flu == 1: return 0.97
        if lyme == 1 and flu == 0: return 0.94
        if lyme == 0 and flu == 1: return 0.09
        if lyme == 0 and flu == 0: return 0.08

    if __name__ == '__main__':
        main()
"""
