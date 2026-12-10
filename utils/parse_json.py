"""
parse_json.py -- Extract a JSON object from an LLM text response.

Models sometimes wrap JSON in ```json fences, sometimes in bare ``` fences,
sometimes surround it with natural-language preamble. This tries strategies
in order of reliability and returns the first one that parses:

  1. ```json ... ``` fenced block (most reliable)
  2. Any ``` ... ``` fenced block
  3. The largest balanced {...} block in the text

If nothing parses it raises ValueError with a preview of the raw text.
"""

import json


def parse_json_response(raw):
    """Return the first parseable JSON object found in `raw` as a dict."""
    text = raw.strip()
    candidates = []

    # Strategy 0: the whole response IS the JSON. This is the common happy
    # path when the model returned just `{...}` with no fences / prose.
    # Try it before the heuristics, which can get confused by `{` or `}`
    # characters inside string values (e.g. snippets of Python code).
    candidates.append(text)

    # Strategy 1: ```json ... ``` fenced blocks
    i = 0
    while True:
        i = text.find("```json", i)
        if i == -1:
            break
        start = i + len("```json")
        end = text.find("```", start)
        if end == -1:
            break
        candidates.append(text[start:end].strip())
        i = end + 3

    # Strategy 2: any ``` ... ``` fenced block (also catches ```plain, etc.)
    i = 0
    while True:
        i = text.find("```", i)
        if i == -1:
            break
        start = i + 3
        # Skip the optional language tag on the first line
        newline = text.find("\n", start)
        if newline != -1 and text[start:newline].strip().isalpha():
            start = newline + 1
        end = text.find("```", start)
        if end == -1:
            break
        candidates.append(text[start:end].strip())
        i = end + 3

    # Strategy 3: every balanced {...} block, largest first
    depth = 0
    block_start = None
    blocks = []
    for idx, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                block_start = idx
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and block_start is not None:
                    blocks.append(text[block_start:idx + 1])
                    block_start = None
    blocks.sort(key=len, reverse=True)
    candidates.extend(blocks)

    last_error = None
    for cand in candidates:
        try:
            return json.loads(cand)
        except json.JSONDecodeError as e:
            last_error = e
            continue

    preview = text[:200] + ("..." if len(text) > 400 else "") + text[-200:]
    raise ValueError(f"No parseable JSON found. Last error: {last_error}. Preview: {preview}")
