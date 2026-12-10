"""
Summary-generation methods.

Each file in this package defines one method: a way to turn a student's
preprocessed record (7-day narrative + snapshots) into a text summary of
their knowledge state.

Contract (every method file exposes exactly this):

    DEFAULT_MODEL = "..."           # model name, or None for methods that
                                    # don't call an LLM
    def generate(student, model):
        '''Return a summary string for `student`. May make any number of
        LLM calls via utils.llm.call / call_with_prefix.'''

What `generate(...)` does internally is up to the method -- some are a
single prompt + LLM call, some run a multi-step strategy with several
calls, some pull retrieval context from external pools. The interface
stays the same so generate.py can run any method without knowing.

generate.py imports methods by name (methods.<name>) and runs them. To
add a new method, drop a new file in this directory -- no registry edit,
no import list to update.
"""
