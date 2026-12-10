"""
aggregate.py -- Compare scoring runs side by side.

Reads per-student result JSONs from one or more score directories and
prints a table: per-method mean score (with SEM), ranked-#1 counts, and
pairwise win rates.

A "score directory" is any dir written by score.py containing per-student
{uid}.json files. Each JSON self-describes its scoring_mode, critic_model,
methods_scored, and identity_score_key so the aggregator doesn't need
foreknowledge of which run it's looking at.

Used as both a library (from compare.py) and a CLI:
    python reporting/aggregate.py                               # auto-discover
    python reporting/aggregate.py DIR1 DIR2
    python reporting/aggregate.py --overlap-only DIR1 DIR2      # only uids in both
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path


# ---- Plotting ----------------------------------------------------------------

# Display labels for the comparison plots. Internal method ids are kept
# in code / paths / cache. The display names below are used only for
# chart axes.
PRETTY_METHOD_NAMES = {
    "bad":                       "No LLM Baseline",
    "concise":                   "Concise",
    "general":                   "Expert Written General",
    "general_v2":                "Expert Written + CIP Context",
    "task_aware":                "Expert Written Task Aware",
    "icl_similar":               "ICL Basic",
    "icl_similar_with_pop":      "ICL Basic + Pop Stats",
    "icl_population_only":       "ICL Pop Stats Only",
    "icl_similar_summary":       "ICL: Similar Summary K=2",
    "icl_similar_summary_k5":    "ICL: Similar Summary K=5",
    "icl_similar_summary_k10":   "ICL: Similar Summary K=10",
    "llm_monkey":                "LLM Monkey",
    "ea_meta":                   "EA: Meta-Prompt",
    "ea_per_student":            "EA: Per-Student",
}

# Fixed x-axis ordering for the per-scorer comparison.png plots so
# every chart can be compared at a glance. Left-to-right = worst-to-best
# expectation (top-right = good convention). Methods not in this list
# are appended at the right end in alphabetical order (see _order_methods).
METHOD_ORDER = [
    "bad",
    "concise",
    "general",
    "general_v2",
    "task_aware",
    "icl_similar",
    "icl_similar_with_pop",
    "icl_population_only",
    "llm_monkey",
    "ea_meta",
    "ea_per_student",
    "icl_similar_summary",
    "icl_similar_summary_k5",
    "icl_similar_summary_k10",
]


def pretty(method_name):
    """Return display label for a method id (falls back to the id)."""
    return PRETTY_METHOD_NAMES.get(method_name, method_name)


def _order_methods(methods):
    """Return `methods` arranged by METHOD_ORDER, with any methods not in
    METHOD_ORDER appended at the right end in alphabetical order. Adding
    a method to METHOD_ORDER pins its position; otherwise it just shows
    up at the right of the chart, which is also "good = top-right."""
    in_order = [m for m in METHOD_ORDER if m in methods]
    extras = sorted(m for m in methods if m not in METHOD_ORDER)
    return in_order + extras

def plot_methods(summary, path, out_path, exclude=None):
    """
    Forest-plot style: one point per method, x sorted ascending by mean
    (best on the right -- top-right = good per Juliette's plot convention).
    y is mean score with a SEM bar (one standard error of the mean).

    exclude: iterable of method names to omit from the chart (data still
    appears in the text tables).
    """
    # Local import so headless setups without matplotlib don't break the CLI.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    excluded = set(exclude or [])
    methods = [m for m in summary["methods"] if m not in excluded]
    if not methods:
        print(f"  (no methods to plot for {path})")
        return None

    # Use the fixed method ordering (METHOD_ORDER) so all per-scorer
    # comparison.png plots share the same x-axis layout. Methods not in
    # the canonical order land at the right in alphabetical order.
    methods_sorted = _order_methods(methods)

    means = [summary["per_method_score"][m]["mean"] for m in methods_sorted]
    sems  = [summary["per_method_score"][m]["sem"]  for m in methods_sorted]
    ns    = [summary["per_method_score"][m]["n"]    for m in methods_sorted]
    err   = [(s if s is not None else 0) for s in sems]

    fig_w = max(6.0, 0.7 * len(methods_sorted) + 2.5)
    fig, ax = plt.subplots(figsize=(fig_w, 6.0))

    x = list(range(len(methods_sorted)))
    ax.errorbar(x, means, yerr=err, fmt="o", color="#1f77b4",
                ecolor="#1f77b4", elinewidth=1.5, capsize=4,
                markersize=7)

    # Annotate each point with the n.
    for xi, (m, n) in enumerate(zip(means, ns)):
        ax.text(xi + 0.12, m, f"n={n}", fontsize=8, va="center",
                color="#444", alpha=0.8)

    ax.set_xticks(x)
    ax.set_xticklabels([pretty(m) for m in methods_sorted], rotation=35, ha="right")
    ax.set_ylabel(f"{summary['score_key']}  (mean +/- SEM)")
    ax.set_title(
        f"{summary['scoring_mode']}  |  critic: {summary['critic']}  |  "
        f"n={summary['n']}\n{path}",
        fontsize=10,
    )
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    ax.axhline(y=0, color="#999", linewidth=0.5, alpha=0.5)
    fig.tight_layout()

    out_path = Path(out_path)
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    return out_path


# ---- Stat helpers ------------------------------------------------------------

def _mean_and_sem(values):
    n = len(values)
    if n == 0:
        return None, None
    m = sum(values) / n
    if n == 1:
        return m, 0.0
    variance = sum((x - m) ** 2 for x in values) / (n - 1)
    return m, math.sqrt(variance / n)


_TEST_METHOD_RE = re.compile(r'_test\d*$')


def _rescore_records(results, axes):
    """In-place rebuild of identity_scores/identity_ranking from a sum of
    named axis_scores fields.

    `axes` is a list like ["calibration", "holistic_fit"]. For each (method,
    student) pair, looks up per_method[m]["axis_scores"][a] for every a in
    axes, sums them, and writes the sum into identity_scores[m]. Methods
    missing any axis on a given student are dropped from that student's
    identity_scores so the intersect filter in summarize() still works.

    Sets identity_score_key on each record to '+'.join(axes) so the printed
    header reflects the rescored key.
    """
    new_key = "+".join(axes)
    for r in results:
        per_method = r.get("per_method") or {}
        new_scores = {}
        for m, pm in per_method.items():
            ax = (pm or {}).get("axis_scores") or {}
            if all(a in ax for a in axes):
                new_scores[m] = sum(ax[a] for a in axes)
        r["identity_scores"] = new_scores
        r["identity_ranking"] = sorted(new_scores, key=new_scores.get, reverse=True)
        r["identity_score_key"] = new_key


def _is_test_method_dir(name):
    """Throwaway prompt-iteration methods follow the convention <method>_test[N].
    We skip them by default in load_results so a stale 10-student variant
    doesn't intersect-collapse a 50-student real run."""
    return bool(_TEST_METHOD_RE.search(name))


def load_results(d, include_test_methods=False):
    """
    Load per-student result records from a score dir. Handles both layouts:

      Flat layout (rubric, *_mixed, old runs):
        <dir>/<uid>.json   -- record already contains all scored methods

      Per-method subdir layout (pmi_same, logpyx_same):
        <dir>/<method>/<uid>.json   -- one per-method file per student
        Records are merged per uid so downstream summarize() sees one
        record per student with all scored methods.

    `include_test_methods=False` (default) drops any method-subdir whose
    name ends in _test or _testN. Pass True if you want them in the table.
    """
    d = Path(d)
    if not d.exists():
        return []

    # Detect subdir layout: a method subdir is any child dir that contains
    # {uid}.json files. (A dir with only a manifest counts too.)
    subdirs = [c for c in d.iterdir() if c.is_dir()]
    has_method_subdirs = any(
        any(f.name != "manifest.json" and f.suffix == ".json" for f in s.iterdir() if f.is_file())
        or (s / "manifest.json").exists()
        for s in subdirs
    ) if subdirs else False

    if has_method_subdirs:
        by_uid = {}
        for sub in subdirs:
            if not include_test_methods and _is_test_method_dir(sub.name):
                continue
            # Use the SUBDIR NAME as the canonical method name. Robust to
            # renamed dirs (e.g. ea_per_student_flash/ where the JSON files
            # inside still claim method="ea_per_student"); without this,
            # two subdirs with the same in-file method name would silently
            # merge and one would overwrite the other.
            dir_method = sub.name
            for f in sorted(sub.glob("*.json")):
                if f.stem in ("manifest", "aggregate"):
                    continue
                try:
                    with open(f) as fp:
                        r = json.load(fp)
                except (json.JSONDecodeError, OSError):
                    continue
                uid = r.get("user_id")
                if not uid:
                    continue
                merged = by_uid.setdefault(uid, {
                    "user_id": uid,
                    "critic_model": r.get("critic_model"),
                    "scoring_mode": r.get("scoring_mode"),
                    "methods_scored": [],
                    "identity_scores": {},
                    "per_method": {},
                    "identity_score_key": r.get("identity_score_key"),
                })
                # Per-method-subdir layout: each file scores ONE method.
                # Take the single score value regardless of in-file key, and
                # store it under dir_method.
                file_scores = r.get("identity_scores", {}) or {}
                file_per_method = r.get("per_method", {}) or {}
                if file_scores:
                    score_val = next(iter(file_scores.values()))
                    merged["identity_scores"][dir_method] = score_val
                if file_per_method:
                    pm_val = next(iter(file_per_method.values()))
                    merged["per_method"][dir_method] = pm_val
                if dir_method not in merged["methods_scored"]:
                    merged["methods_scored"].append(dir_method)
        for rec in by_uid.values():
            rec["identity_ranking"] = sorted(
                rec["identity_scores"], key=rec["identity_scores"].get, reverse=True
            )
        return list(by_uid.values())

    # Flat layout.
    out = []
    for f in sorted(d.glob("*.json")):
        if f.stem in ("manifest", "aggregate", "report", "config"):
            continue
        try:
            with open(f) as fp:
                out.append(json.load(fp))
        except (json.JSONDecodeError, OSError):
            continue
    return out


def summarize(results, intersect=True):
    """Collapse a list of per-student results into a stats dict.

    intersect=True (default): restrict to students for whom EVERY method (in
    the union across all results) has a score. This makes per-method means,
    rank1, and pairwise win rates apples-to-apples -- otherwise a method that
    failed on 1 student (e.g. concise blocked by Gemini safety) ends up
    averaged over a different student set than the rest. Set intersect=False
    to see per-method n discrepancies.
    """
    if len(results) == 0:
        return {
            "n": 0, "critic": "?", "scoring_mode": "?",
            "methods": [], "score_key": "?",
            "per_method_score": {}, "rank1": {},
            "pairwise": {}, "uids": [],
        }

    first = results[0]
    # Union methods across ALL files -- a single dir can hold results from
    # multiple runs (e.g. a leftover 3-student smoke test sitting alongside
    # a 148-student real run). Reading methods from only the first file
    # would silently hide methods that only appear in later files.
    methods = []
    for r in results:
        r_methods = r.get("methods_scored") or list(r.get("identity_scores", {}).keys())
        for m in r_methods:
            if m not in methods:
                methods.append(m)
    score_key = first.get("identity_score_key", "?")

    # Apples-to-apples: drop students missing any method's score. We report
    # the dropped count so it's auditable, not silent.
    n_dropped = 0
    if intersect:
        method_set = set(methods)
        kept = [r for r in results
                if method_set.issubset(set(r.get("identity_scores", {}).keys()))]
        n_dropped = len(results) - len(kept)
        results = kept

    n = len(results)

    # Track per-method and per-pair sample sizes so rank1 and pairwise
    # denominators are correct even when methods were scored on disjoint
    # subsets of students (common under --merge).
    #
    # Tie semantics. The score is the integer sum of 3 1-5 axes (range 3-15)
    # for fast_rubric/rubric, so ties at the top happen often -- "tie" means
    # exact score equality. We report both:
    #   rank1   -- STRICT wins: method is the unique max scorer.
    #   top_tier -- method is among the max scorers (incl. ties at top).
    # Top_tier - rank1 = how often this method tied with at least one other.
    per_method_score = {m: [] for m in methods}
    rank1 = {m: 0 for m in methods}             # STRICT rank-1: no credit on ties
    top_tier = {m: 0 for m in methods}          # method is at the max (ties OK)
    rank1_den = {m: 0 for m in methods}         # students scored for this method
    rank1_ties = 0                              # students with no unique top method
    tie_set_size = []                           # size of top tie set when ties happen
    for r in results:
        scored_here = [m for m in methods if m in r.get("identity_scores", {})]
        for m in scored_here:
            per_method_score[m].append(r["identity_scores"][m])
            rank1_den[m] += 1
        # Strict rank-1: a method only gets credit if it's the UNIQUE max scorer
        # for this student. Ties at the top don't go to anyone (avoids the
        # positional-bias bug where dict-iteration order picked a winner).
        scores_here = r.get("identity_scores", {})
        if scores_here:
            max_score = max(scores_here.values())
            top_methods = [m for m, s in scores_here.items() if s == max_score]
            for m in top_methods:
                if m in top_tier:
                    top_tier[m] += 1
            if len(top_methods) == 1 and top_methods[0] in rank1:
                rank1[top_methods[0]] += 1
            elif len(top_methods) > 1:
                rank1_ties += 1
                tie_set_size.append(len(top_methods))

    # Pairwise: gt/ge counts AND the denominator (students co-scored for both).
    pairwise = {}
    for a in methods:
        for b in methods:
            if a == b:
                continue
            gt = ge = den = 0
            for r in results:
                if a in r["identity_scores"] and b in r["identity_scores"]:
                    den += 1
                    if r["identity_scores"][a] > r["identity_scores"][b]:
                        gt += 1
                    if r["identity_scores"][a] >= r["identity_scores"][b]:
                        ge += 1
            pairwise[(a, b)] = {"gt": gt, "ge": ge, "den": den}

    stats = {m: _mean_and_sem(per_method_score[m]) for m in methods}

    return {
        "n": n,
        "n_dropped_partial": n_dropped,  # students dropped by intersect filter
        "critic": first.get("critic_model", "?"),
        "scoring_mode": first.get("scoring_mode", "?"),
        "methods": methods,
        "score_key": score_key,
        "per_method_score": {
            m: {"mean": stats[m][0], "sem": stats[m][1], "n": len(per_method_score[m])}
            for m in methods
        },
        "rank1": rank1,
        "rank1_den": rank1_den,  # per-method students scored (for denominator)
        "rank1_ties": rank1_ties,  # students with no unique top scorer (no method credited)
        "top_tier": top_tier,  # method got the max score (incl. ties)
        "tie_set_size_avg": (sum(tie_set_size) / len(tie_set_size)) if tie_set_size else None,
        # Tuple keys don't JSON-serialize; in-memory stays tuple-keyed for
        # _fmt_rate lookups, but we expose a JSON-safe copy at "pairwise".
        "pairwise": {f"{a} > {b}": v for (a, b), v in pairwise.items()},
        "_pairwise_tuple_keyed": pairwise,
        "uids": [r["user_id"] for r in results if r.get("user_id")],
    }


# ---- Formatting --------------------------------------------------------------

def _fmt_mean_sem(cell):
    if cell["mean"] is None:
        return "n/a"
    return f"{cell['mean']:+.3f} ± {cell['sem']:.3f}  (n={cell['n']})"


def _fmt_rate(num, den):
    if not den:
        return "n/a"
    return f"{num}/{den}  ({num/den:.0%})"


def short_label(path):
    """
    New scheme: eval/scores/.../pmi_mixed__opus -> 'pmi_mixed (opus)'
    Legacy:    eval/sets/v2/apr15_eval_1k_gemini_opus_promptnce_pmi_same_results
               -> 'pmi_same (opus)'
    """
    name = Path(path).name
    # New scheme (double-underscore separator)
    if "__" in name:
        parts = name.split("__")
        if len(parts) >= 2:
            return f"{parts[0]} ({parts[1]})"
    # Legacy v1/v2 scheme: apr15_eval_1k_gemini_{critic}_promptnce_{mode}_results
    stripped = name.replace("_results", "").replace("apr15_eval_1k_gemini_", "")
    # stripped is e.g. "opus_promptnce_pmi_same" -> try to parse (critic)_promptnce_(mode)
    if "_promptnce_" in stripped:
        critic, mode = stripped.split("_promptnce_", 1)
        return f"{mode} ({critic})"
    return stripped


def print_single_run(summary, path, header=True):
    """Self-contained per-run table: means, rank1, full pairwise grid."""
    methods = summary["methods"]
    n = summary["n"]

    if header:
        print()
        print("=" * 72)
        print(f"  {summary['scoring_mode']}  |  critic: {summary['critic']}  |  "
              f"score key: {summary['score_key']}  |  n={n}")
        print(f"  dir: {path}")
        n_dropped = summary.get("n_dropped_partial", 0)
        if n_dropped:
            print(f"  intersect: dropped {n_dropped} student(s) missing scores "
                  f"for at least one method (use --include-partial to keep)")
        print("=" * 72)

    if n == 0:
        print("\n  (no results in this dir)")
        return

    # Sort orderings -- each section sorted by its own metric, descending.
    # `methods_by_mean` is also reused for the pairwise grid (rows + cols),
    # which makes the matrix visually a "skill ladder" reading top-left
    # (best) to bottom-right (worst).
    def _mean_or_neg_inf(m):
        v = summary["per_method_score"][m]["mean"]
        return v if v is not None else -math.inf
    methods_by_mean = sorted(methods, key=_mean_or_neg_inf, reverse=True)
    methods_by_rank1 = sorted(methods,
                              key=lambda m: summary["rank1"].get(m, 0),
                              reverse=True)

    print()
    print("  Mean score per method (sorted high to low):")
    print(f"    {'method':<30} {'mean ± SEM':>28}")
    print(f"    {'-'*30} {'-'*28}")
    for m in methods_by_mean:
        s = summary["per_method_score"][m]
        print(f"    {m:<30} {_fmt_mean_sem(s):>28}")

    print()
    print("  Ranked #1 (strict win + top-tier; sorted by strict wins):")
    print("    A 'tie' = exact equal integer score (fast_rubric / rubric scores")
    print("    are sums of 1-5 axes, range 3-15, so ties at the top are common).")
    print("    strict_win = sole max scorer.   top_tier = max scorer incl. ties.")
    print(f"    {'method':<30} {'strict #1':>14} {'top tier':>14}")
    print(f"    {'-'*30} {'-'*14} {'-'*14}")
    for m in methods_by_rank1:
        den = summary.get("rank1_den", {}).get(m, n)
        strict_str = _fmt_rate(summary['rank1'].get(m, 0), den)
        tier_str   = _fmt_rate(summary['top_tier'].get(m, 0), den)
        print(f"    {m:<30} {strict_str:>14} {tier_str:>14}")
    ties = summary.get("rank1_ties", 0)
    avg_tie = summary.get("tie_set_size_avg")
    if ties:
        avg_str = f", avg {avg_tie:.1f}-way" if avg_tie else ""
        print(f"    {'(students with top-ties)':<30} {ties}/{n}  ({ties/n:.0%}){avg_str}")

    if len(methods) >= 2:
        print()
        print("  Pairwise win rates (row > column, strict; rows + cols sorted by mean):")
        colw = max(16, max(len(m) for m in methods) + 2)
        header_row = " " * 30 + "".join(f"{m:<{colw}}" for m in methods_by_mean)
        print(header_row)
        for a in methods_by_mean:
            cells = []
            for b in methods_by_mean:
                if a == b:
                    cells.append(f"{'—':<{colw}}")
                else:
                    p = summary["_pairwise_tuple_keyed"].get((a, b), {})
                    den = p.get("den", 0)
                    if den == 0:
                        cells.append(f"{'—':<{colw}}")
                    else:
                        cells.append(f"{_fmt_rate(p.get('gt', 0), den):<{colw}}")
            print(f"    {a:<28}" + "".join(cells))


def print_comparison(summaries, paths, overlap_only=False):
    """Side-by-side column comparison of multiple runs."""
    if not summaries:
        print("Nothing to compare.")
        return

    labels = [short_label(p) for p in paths]
    all_methods = []
    for s in summaries:
        for m in s["methods"]:
            if m not in all_methods:
                all_methods.append(m)

    col_w = max(30, max(len(l) for l in labels) + 2)

    def row(name, cells, indent=""):
        print(f"  {indent}{name:<32}" + "".join(f"{str(c):<{col_w}}" for c in cells))

    print()
    print("=" * (34 + col_w * len(summaries)))
    print(f"  Comparison of {len(summaries)} run(s)"
          f"{'  [overlap-only]' if overlap_only else ''}")
    print("=" * (34 + col_w * len(summaries)))
    print()
    row("metric", labels)
    row("", ["-" * (col_w - 2) for _ in summaries])
    row("scoring_mode",     [s["scoring_mode"]  for s in summaries])
    row("critic model",     [s["critic"]        for s in summaries])
    row("score key",        [s["score_key"]     for s in summaries])
    row("n students",       [s["n"]             for s in summaries])

    print()
    row("── mean per method ──", [""] * len(summaries))
    for m in all_methods:
        cells = []
        for s in summaries:
            if m in s["per_method_score"]:
                cells.append(_fmt_mean_sem(s["per_method_score"][m]))
            else:
                cells.append("—")
        row(m, cells, indent="  ")

    print()
    row("── ranked #1 ──", [""] * len(summaries))
    for m in all_methods:
        cells = []
        for s in summaries:
            if m not in s["methods"]:
                cells.append("—")
            else:
                cells.append(_fmt_rate(s["rank1"].get(m, 0), s["n"]))
        row(m, cells, indent="  ")

    # Only show pairwise rows for pairs that appear in at least one run.
    shown_pairs = []
    for a in all_methods:
        for b in all_methods:
            if a == b:
                continue
            if any((a, b) in s["_pairwise_tuple_keyed"] for s in summaries):
                shown_pairs.append((a, b))

    if shown_pairs:
        print()
        row("── pairwise win rates (strict) ──", [""] * len(summaries))
        for a, b in shown_pairs:
            cells = []
            for s in summaries:
                p = s["_pairwise_tuple_keyed"].get((a, b))
                if p is None:
                    cells.append("—")
                else:
                    cells.append(_fmt_rate(p["gt"], s["n"]))
            row(f"{a} > {b}", cells, indent="  ")

    print()
    print("  Result directories:")
    for p, label in zip(paths, labels):
        print(f"    {label:<26} {p}")


# ---- CLI ---------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="*", help="score dirs to compare (auto-discover under eval/<bucket>/scores/ if empty)")
    ap.add_argument("--overlap-only", action="store_true",
                    help="restrict stats to uids scored in ALL dirs")
    ap.add_argument("--merge", action="store_true",
                    help="merge passed dirs into a single virtual run. Use when you ran "
                         "pmi_same (or logpyx_same) separately for each method and want one "
                         "combined table. Requires dirs share scoring_mode + critic.")
    ap.add_argument("--root", default=None,
                    help="root dir for auto-discovery (default: walk eval/<bucket>/scores/ for every bucket with a dataset.json)")
    ap.add_argument("--plot", action="store_true",
                    help="also save a per-method scatter+errorbar plot "
                         "(mean +/- 95%% CI) to <score_dir>/comparison.png. "
                         "Methods whose bars overlap are not significantly "
                         "different at 95%%.")
    ap.add_argument("--include-partial", action="store_true",
                    help="include students who are missing scores for some methods "
                         "(default: drop them so per-method means are apples-to-apples)")
    ap.add_argument("--exclude", nargs="*", default=None,
                    help="method names to omit from the comparison.png plot "
                         "(text tables still include them)")
    ap.add_argument("--score-key", default=None,
                    help="rescore each method as a sum of axis_scores fields, "
                         "given as a +-joined list (e.g. calibration+holistic_fit). "
                         "Only meaningful for scorers that record per-method "
                         "axis_scores (rubric, fast_rubric_*). Default: use the "
                         "identity_scores written by the scorer (typically 'overall').")
    args = ap.parse_args()
    intersect = not args.include_partial
    exclude = args.exclude or []
    rescore_axes = [a for a in (args.score_key or "").split("+") if a]

    def _discover_score_dirs():
        """Walk eval/<bucket>/scores/ for every bucket with a dataset.json, find every dir
        that has a manifest.json (a scoring run). For 'same' scorers like pmi_same that
        nest per-method subdirs (pmi_same/general/manifest.json), skip the inner manifest
        so we report at the scorer level, not the method level."""
        from utils import datasets as _ds
        out = []
        seen = set()
        for bucket in _ds.discover_buckets():
            scores_root = _ds.scores_dir(bucket)
            if not scores_root.exists():
                continue
            for mp in scores_root.rglob("manifest.json"):
                d = mp.parent
                # If a parent dir is also a score dir, skip this inner one.
                ancestor = d.parent
                while ancestor != scores_root and ancestor != ancestor.parent:
                    if (ancestor / "manifest.json").exists():
                        break
                    ancestor = ancestor.parent
                else:
                    if str(d) not in seen:
                        seen.add(str(d))
                        out.append(d)
                    continue
                # else branch was taken (i.e. found an ancestor with manifest) - skip d
        return sorted(out, key=lambda p: str(p))

    if args.dirs:
        dirs = [Path(d) for d in args.dirs]
        missing = [d for d in dirs if not d.exists()]
        if missing:
            print("ERROR: the following dirs do not exist:")
            for d in missing:
                print(f"  {d}")
            print("\nCheck for typos. Available score dirs:")
            for d in _discover_score_dirs():
                print(f"  {d}")
            sys.exit(1)
    else:
        if args.root:
            root = Path(args.root)
            if not root.exists():
                print(f"Auto-discovery root {root} does not exist.")
                return
            dirs = []
            for sub1 in sorted(root.iterdir()):
                if sub1.is_dir():
                    for sub2 in sorted(sub1.iterdir()):
                        if sub2.is_dir():
                            dirs.append(sub2)
        else:
            dirs = _discover_score_dirs()
        if not dirs:
            print("No score dirs found.")
            return

    per_dir_results = {str(d): load_results(d) for d in dirs}

    if rescore_axes:
        for d in dirs:
            _rescore_records(per_dir_results[str(d)], rescore_axes)

    if args.overlap_only:
        uid_sets = [set(r["user_id"] for r in per_dir_results[str(d)]) for d in dirs]
        common = set.intersection(*uid_sets) if uid_sets else set()
        print(f"Overlap-only: {len(common)} uids scored in all {len(dirs)} dirs")
        per_dir_results = {
            str(d): [r for r in per_dir_results[str(d)] if r["user_id"] in common]
            for d in dirs
        }

    if args.merge:
        # Merge per user_id: for each student, combine identity_scores dicts
        # across dirs into one record. This is what you want when you ran
        # the same scorer separately for different methods (e.g. pmi_same
        # once for general+task_aware, then once with --tag concise_only),
        # because pairwise joins require both methods in the same record.
        modes = set()
        critics = set()
        score_keys = set()
        by_uid = {}
        for d in dirs:
            for r in per_dir_results[str(d)]:
                modes.add(r.get("scoring_mode"))
                critics.add(r.get("critic_model"))
                score_keys.add(r.get("identity_score_key"))
                uid = r.get("user_id")
                if not uid:
                    continue
                merged = by_uid.setdefault(uid, {
                    "user_id": uid,
                    "critic_model": r.get("critic_model"),
                    "scoring_mode": r.get("scoring_mode"),
                    "methods_scored": [],
                    "identity_scores": {},
                    "identity_score_key": r.get("identity_score_key"),
                })
                methods_here = r.get("methods_scored") or list(r.get("identity_scores", {}).keys())
                for m in methods_here:
                    if m not in merged["methods_scored"]:
                        merged["methods_scored"].append(m)
                merged["identity_scores"].update(r.get("identity_scores", {}))
        if len(modes) > 1:
            print(f"ERROR: --merge requires same scoring_mode; got {modes}")
            sys.exit(1)
        if len(critics) > 1:
            print(f"ERROR: --merge requires same critic; got {critics}")
            sys.exit(1)
        # Recompute identity_ranking per student from the joined scores.
        for rec in by_uid.values():
            rec["identity_ranking"] = sorted(
                rec["identity_scores"], key=rec["identity_scores"].get, reverse=True
            )
        merged_records = list(by_uid.values())
        merged = summarize(merged_records, intersect=intersect)
        # Synthesize a virtual path label showing the merge source
        virt = Path(f"[merged: {', '.join(Path(d).name for d in dirs)}]")
        print_single_run(merged, virt)
        if args.plot:
            # Drop the merged plot under the first dir's eval-set plots/ tree
            # since the virtual path is not a real location.
            d0 = Path(dirs[0])
            out_dir = d0.parent / "plots" / d0.name
            out_dir.mkdir(parents=True, exist_ok=True)
            out = out_dir / "comparison.png"
            saved = plot_methods(merged, virt, out, exclude=exclude)
            if saved:
                print(f"\n  Plot saved: {saved}")
        return

    summaries = [summarize(per_dir_results[str(d)], intersect=intersect) for d in dirs]

    if len(dirs) == 1:
        print_single_run(summaries[0], dirs[0])
    else:
        print_comparison(summaries, dirs, overlap_only=args.overlap_only)

    if args.plot:
        print()
        for d, s in zip(dirs, summaries):
            d = Path(d)
            out_dir = d.parent / "plots" / d.name
            out_dir.mkdir(parents=True, exist_ok=True)
            out = out_dir / "comparison.png"
            saved = plot_methods(s, d, out, exclude=exclude)
            if saved:
                print(f"  Plot saved: {saved}")


if __name__ == "__main__":
    main()
