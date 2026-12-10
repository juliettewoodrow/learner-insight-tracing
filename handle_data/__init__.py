"""
handle_data -- Scripts that produce the raw and preprocessed eval data.

Nothing here calls the critic or generates summaries. These are the
steps between raw Firebase downloads (under data/) and the normalized
per-student JSONs that methods/scorers consume.

    build_eval_set.py   -- config-driven eval-set builder (filters by
                            novel-chars + activity thresholds)
    build_large_eval.py -- simpler all-of-CIP5 builder used for apr15_eval_1k
    preprocess.py       -- compress a student's 7-day raw logs into a
                            single text narrative
    build_target_viewer.py -- HTML viewer of the 60-min target window (diag)

Run each directly, e.g.:
    python handle_data/preprocess.py --eval-set apr15_eval_1k
    python handle_data/build_large_eval.py
"""
