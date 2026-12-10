"""
futures/ -- target-side transforms for CPP-style scorers.

A "future" is a piece of text used as the y in CPP's identification game.
The default future (in scorers/cpp.py) is the student's raw code at the
target horizon. Modules in this package compute *alternative* futures
that strip surface syntax or aggregate signal across a window, so a
summary cannot win the CPP game by predicting syntactic style.

Each module exposes:
    DEFAULT_MODEL    -- str
    compute(student, model)
        Returns a dict with keys: text, source. Caller wraps it into the
        per-student JSON written under eval/<bucket>/futures/<transform>/.

The transform is method-independent (a property of the student's actual
future, not any summary), so it's computed once per student and reused
across every CPP-variant scorer run.
"""
