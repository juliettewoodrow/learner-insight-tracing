"""
embed.py -- Build a materialized embedding index for a summary corpus.

    python embed.py general_v2 --eval-set cip4_pool

Reads eval/summaries/<eval-set>/<method>/<uid>.json files, computes
gemini-embedding-2 (or another model) over each summary, and writes:

    eval/embeddings/<eval-set>/<method>__<embed_slug>__<dim>d/
        uids.json     -- list of uids in matrix-row order
        matrix.npy    -- (N, dim) float32 numpy matrix
        manifest.json -- model + dim + ts + summaries_dir

This step is independent of any retrieval method. icl_similar_summary
(and any future ICL method that needs summary embeddings) reads this
index when it runs -- so the embedding work is *deliberate*, not a
side-effect of running the method on a target student.

Idempotent: per-text embeddings are cached at cache/embeddings/<sha>.json,
so re-running this with unchanged summaries is free. Re-run it after
adding more summaries to the dir -- it'll only API-call the new ones.

Examples:
    # Build the CIP4 retrieval index (used by icl_similar_summary)
    python embed.py general_v2 --eval-set cip4_pool

    # Custom embed model / dim
    python embed.py general_v2 --eval-set cip4_pool \\
        --model gemini-embedding-001 --output-dim 768
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent / ".env")

from utils import embeddings
from utils import datasets as ds
from utils.token_tracker import tracker


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("method",
                    help="method dir name under eval/summaries/<eval-set>/")
    ap.add_argument("--eval-set", required=True,
                    help="e.g. cip4_pool")
    ap.add_argument("--model", default=embeddings.DEFAULT_MODEL,
                    help=f"embedding model (default: {embeddings.DEFAULT_MODEL})")
    ap.add_argument("--output-dim", type=int, default=embeddings.DEFAULT_DIM,
                    help=f"output dimensionality (default: {embeddings.DEFAULT_DIM})")
    ap.add_argument("--summaries-dir", default=None,
                    help="override the summaries dir (default: eval/summaries/<eval-set>/<method>)")
    ap.add_argument("--output-dir", default=None,
                    help="override the output index dir (default: eval/embeddings/<eval-set>/<method>__<slug>__<dim>d)")
    args = ap.parse_args()

    summaries_dir = Path(args.summaries_dir) if args.summaries_dir \
        else ds.summaries_dir(args.eval_set, args.method)
    output_dir = Path(args.output_dir) if args.output_dir \
        else embeddings.standard_index_dir(summaries_dir, args.model, args.output_dim)

    print(f"  summaries dir : {summaries_dir}")
    print(f"  output dir    : {output_dir}")
    print(f"  model         : {args.model}")
    print(f"  output dim    : {args.output_dim}")
    print()

    if not summaries_dir.exists():
        print(f"ERROR: {summaries_dir} does not exist. Generate summaries first:", file=sys.stderr)
        print(f"       python generate.py {args.method} --eval-set {args.eval_set}",
              file=sys.stderr)
        sys.exit(1)

    result = embeddings.materialize_index(
        summaries_dir, output_dir,
        model=args.model, output_dim=args.output_dim,
    )

    print(f"\n  done. {len(result['uids'])} embeddings indexed at {output_dir}/")
    tracker.print_summary(model=args.model)


if __name__ == "__main__":
    main()
