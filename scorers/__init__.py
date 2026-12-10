"""
Scorers.

Each file in this package scores a set of methods against a pool of
students. Every scorer exposes:

    DEFAULT_CRITIC = "gemini-3.1-pro-preview"
    def score_one(record, pool, methods, critic, mix_pool_methods=None, ...)
        '''Score one student across `methods`, return a per-student result
        dict with identity_scores / identity_ranking / per_method fields.'''

score.py imports the scorer by name (scorers.<name>) and loops over the
pool in parallel, passing `methods` from --methods and `mix_pool_methods`
from --mix-pool-methods.

Shared helpers live in scorers.common:
    candidates -- distractor sampling (same-method or mixed across methods)
    marginal   -- grounding-example sampling for PMI marginal prompts
    prompts    -- CONDITIONAL and MARGINAL prompt strings (verbatim apr22)
"""
