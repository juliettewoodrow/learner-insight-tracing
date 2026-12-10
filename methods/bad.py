"""
bad.py -- Control method: a static "bad" summary, identical for every student.

Used as a lower-bound sanity check: a well-calibrated scorer should rank
`bad` below any LLM-written summary. No LLM calls.
"""

DEFAULT_MODEL = None  # no LLM call


BAD_SUMMARY = "This student is confused about everything."


def generate(student, model):
    """Return the static bad summary. `student` and `model` are ignored."""
    return BAD_SUMMARY
