# Learner Insight Tracing (LIT)

Code and prompts for **"Learner Insight Tracing: Natural Language Knowledge States
that Predict Future Work"** (Juliette Woodrow, Zikun Zhu, Chris Piech), accepted as a
full research paper at **LAK 2027** and published in the *Journal of Learning Analytics*
LAK27 proceedings special section.

LIT generates a short natural-language **Insight** describing what a student
understands and where they are struggling, from the student's recent work, and
evaluates the Insight by how well it predicts the student's future work. Prediction is
scored with **PromptNCE**, a zero-shot contrastive estimator: the true future is hidden
among K=9 distractor futures from other students on the same assignment plus an
explicit OTHER option, and the score is the probability the evaluator assigns to the
true future.

## What is in this repository

| Directory | Contents |
|---|---|
| `methods/` | The 18 Insight generators compared in the paper (plus `general_v2`, used to build the HyDE support corpus). Each exposes `DEFAULT_MODEL` and `generate(student, model)`. |
| `prompts/` | Every generation prompt, per method and per course or bucket. These are the exact strings used in the experiments. |
| `scorers/` | `cpp_conceptual.py` (conceptual prediction score, the primary metric) and `cpp.py` (exact work prediction score), plus shared candidate sampling and PMF parsing in `scorers/common/`. |
| `futures/` | `conceptual.py`, which turns a student's first 5 minutes on the target assignment into the conceptual future summary. |
| `utils/` | LLM dispatch and caching, token and cost tracking, dataset helpers, retrieval and embeddings, and `briefs/` with the assignment descriptions given to the models. |
| `handle_data/falconcode/` | Scripts that turn the public FalconCode logs into evaluation buckets and retrieval support pools. The equivalent scripts for the two private courses are not released. |
| `paper_prompts/` | Prompt excerpts that were cut from the paper appendix for space: the conceptual future summary prompt, the conceptual prediction scoring prompt, and the holistic group-summary prompt used in the Code in Place deployment. |
| `eval/<bucket>/dataset.json` | Configuration for each of the nine (course, target assignment) buckets. |

Entry points: `generate.py METHOD...`, `score.py SCORER METHOD...`, `compute_future.py`,
`embed.py`. All are idempotent and resumable. `full_history` is a
virtual method that `score.py` handles directly.

## Paper name to method name

| Paper | `methods/` |
|---|---|
| Full History | `full_history` (virtual) |
| Context-Free Baseline | `bad` |
| Expert Written Prompt | `general` |
| Expert Written Prompt + Assignment | `task_aware` |
| Expert Written Prompt + 50-Word Cap | `concise` |
| Claim-Calibrated Generation | `claim_calibrated` |
| Calibrated Rewrite | `calibrated_rewrite` |
| Activity kNN Retrieval | `icl_similar` |
| Prior Cohort Statistics | `icl_population_only` |
| Activity kNN + Prior Cohort Statistics | `icl_similar_with_pop` |
| HyDE | `icl_similar_summary` |
| HyDE + Calibration | `icl_calibrated` |
| Rubric Based | `longform_multi_sections` |
| Chain of Thought | `longform_conceptual` |
| Recurrent + Rubric Based | `recursive_multi_sections` |
| Recurrent + Chain of Thought | `recursive_longform_conceptual` |
| Recurrent + HyDE | `recursive_icl_anchor_all_steps` |
| Recurrent + Initial HyDE | `recursive_icl_anchor` |
| 25% of History Only | `last_chunk_only` |

## Data

The paper evaluates 2,240 students across nine assignments in three courses. Two of the
courses (Code in Place and Stanford CS109) contain private student data that cannot be
released; their raw logs, per-student files and student id lists are not in this
repository. The third course uses **FalconCode**, a CS1 dataset available from its authors
(https://doi.org/10.1145/3545945.3569822). Nothing from FalconCode is redistributed here:
no logs, no student ids, and no problem statements. Obtain FalconCode yourself, place the
raw files under `data/falconcode/`, and run the scripts in `handle_data/falconcode/` to
rebuild the evaluation buckets and the student splits. The splits are deterministic
(sorted ids, no randomness), so a rebuild from the same FalconCode release yields the same
student lists. The paper's evaluation set was a 300-student sample of each bucket's
validation split (all 162 students for `titanicfares`).

The three FalconCode assignment briefs in `utils/briefs/falconcode_*.py` are left empty.
Each file's docstring says which row of `falconcode_v1_table_problems.csv` to paste in.

## Models and cost

Generation and the PromptNCE critic use `gemini-3.1-pro-preview` through the Gemini API.
HyDE embeddings use `gemini-embedding-2` (768 dimensions). Set `GEMINI_API_KEY` in a
`.env` file. Every LLM call is cached in `cache/llm_responses/` keyed by
`sha256(model + prompt)`, so re-running with unchanged prompts makes no API calls.
Because the cache key includes the prompt text, prompts in `prompts/` should be copied
to a new method rather than edited in place if you want to preserve reproducibility.

## Reproducing the FalconCode results

```bash
pip install -r requirements.txt
python handle_data/falconcode/build_eval.py && python handle_data/falconcode/preprocess.py
python handle_data/falconcode/build_uid_splits.py
python handle_data/falconcode/build_pool.py && python handle_data/falconcode/build_pool_stats.py
python generate.py general --eval-set falconcode_sp21_pool_lsn20_popularnames   # HyDE corpus
python embed.py general --eval-set falconcode_sp21_pool_lsn20_popularnames
python compute_future.py conceptual --eval-set falconcode_fa21_popularnames
python generate.py bad general task_aware concise claim_calibrated calibrated_rewrite \
    icl_similar icl_similar_with_pop icl_population_only icl_similar_summary icl_calibrated \
    longform_multi_sections longform_conceptual recursive_multi_sections \
    recursive_longform_conceptual recursive_icl_anchor recursive_icl_anchor_all_steps \
    last_chunk_only --eval-set falconcode_fa21_popularnames \
    --eligible-uids eval/falconcode_fa21_popularnames/uids/validation.json   # written by build_uid_splits.py
python score.py cpp_conceptual full_history bad general ... --eval-set falconcode_fa21_popularnames
python score.py cpp            full_history bad general ... --eval-set falconcode_fa21_popularnames
```

Repeat for `falconcode_fa21_education` and `falconcode_fa21_titanicfares`. Per-student
scores are written to `eval/<bucket>/scores/<model>/<scorer>/<method>/`; `score.py` prints
the mean PromptNCE score per method when it finishes.

## Citation

```bibtex
@article{woodrow2027lit,
  title   = {Learner Insight Tracing: Natural Language Knowledge States that Predict Future Work},
  author  = {Woodrow, Juliette and Zhu, Zikun and Piech, Chris},
  journal = {Journal of Learning Analytics},
  note    = {LAK27 proceedings special section},
  year    = {2027}
}
```

PromptNCE: Woodrow et al., "PromptNCE: Zero-Shot Pointwise Mutual Information from
Prompted Language Models," COLM 2026. https://arxiv.org/abs/2605.21776
