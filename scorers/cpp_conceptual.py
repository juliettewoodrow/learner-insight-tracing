"""
cpp_conceptual.py -- CPP variant where the future is a structured concept-state account.

Identical CPP identification game as scorers/cpp.py, but the K=9+1+OTHER
candidates are LLM-produced concept-state accounts of the student's first 5
minutes of work on the target assignment (one per student, computed once by
`python compute_future.py conceptual`). The account author saw every
intermediate code state in the window and wrote a four-section JSON
(overview / misconceptions / clear understandings / resolved during window)
with grounded evidence per bullet, then rendered to a labeled-section text.

A summary that wins this game must predict the student's CONCEPTUAL
trajectory over the first 5 minutes, not their syntactic style.

Run:
    python compute_future.py conceptual --eval-set cip5_khansole
    python score.py cpp_conceptual bad general task_aware --horizons 5min

The transform is loaded from eval/<bucket>/futures/conceptual/<uid>.json
(score.py builds the pool/distractor_pool by reading these). Same-method
subdir layout under scores/.
"""

from scorers.common import cpp_conceptual_prompts as prompts_mod
from scorers.common.cpp_transformed import make_score_one


DEFAULT_CRITIC = "gemini-3.1-pro-preview"
SCORING_MODE = "cpp_conceptual"
SCORE_KEY = "log_p_f_given_s"

TRANSFORM_NAME = "conceptual"


score_one = make_score_one(
    scoring_mode=SCORING_MODE,
    transform_name=TRANSFORM_NAME,
    prompts_mod=prompts_mod,
)
