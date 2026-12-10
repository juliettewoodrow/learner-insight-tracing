"""
utils/prompts.py -- single helper for loading per-(method, bucket) prompt modules
with a course-shared fallback.

Methods/scorers store their prompts under
    prompts/<method_dir>/<method_dir>_<bucket>.py        # bucket-specific
    prompts/<method_dir>/<method_dir>_<course>.py        # course-shared fallback

CS109 buckets all share the same method prompts (CS109_CONTEXT and the brief
get injected at runtime, not baked into the prompt module), so we keep ONE
file per method under the course key "cs109" and let every cs109_* bucket
fall back to it. CIP buckets (currently only cip5_khansole) keep per-bucket
files because the apr22-frozen prompts are byte-identical to a specific
cache-stable version.

scoring_common is the exception: its strings are concatenated with the brief
at module-load time, so each bucket needs its own module and there is no
course-shared fallback.
"""

import importlib


def load_prompt_module(method_dir, bucket):
    """Load prompts.<method_dir>.<method_dir>_<bucket>, falling back to a
    course-shared module if the per-bucket file doesn't exist."""
    try:
        return importlib.import_module(f"prompts.{method_dir}.{method_dir}_{bucket}")
    except ModuleNotFoundError:
        course = _course_key(bucket)
        if course is None:
            raise
        return importlib.import_module(f"prompts.{method_dir}.{method_dir}_{course}")


def _course_key(bucket):
    """Course-shared key for a bucket, or None if no fallback is configured."""
    if bucket.startswith("cs109_"):
        return "cs109"
    if bucket.startswith("falconcode_"):
        return "falconcode"
    return None
