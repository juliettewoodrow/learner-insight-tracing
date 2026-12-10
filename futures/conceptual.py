"""
conceptual.py -- structured concept-state account of the student's first 5 minutes.

Sibling of futures/future_narrative.py. Both read the same in-window
intermediate trace (via futures/_raw_logs.py) and ask the LLM to write
a teacher-style account stripped of surface syntax. Different shape:

  future_narrative -> 4-7 sentences of prose
  conceptual       -> JSON with named sections:
        overview                  one-sentence high-level claim
        misconceptions            [{claim, evidence}, ...]
        clear_understandings      [{claim, evidence}, ...]
        resolved_during_window    [{claim, evidence}, ...]    (was wrong -> right)

We render that JSON to a plain-text block and store it as the `text`
field, so the CPP candidate-rendering pipeline picks it up unchanged.
The raw JSON is also kept on disk in `structured` for inspection.

Hard constraints in the prompt:
- Every claim AND its evidence must be at the conceptual / behavior level.
  No variable names, function names, syntax tokens, or formatting talk.
- The model must NOT assert anything that isn't directly supported by the
  trace. Empty arrays are allowed.

compute(student, model):
    Reads first-5-min intermediate snapshots via futures/_raw_logs.py.
    Returns {"text", "horizon", "source", "structured"}.
"""

from futures import _raw_logs
from utils import llm
from utils.parse_json import parse_json_response


DEFAULT_MODEL = "gemini-3.1-pro-preview"

WINDOW_MINUTES = 5
HORIZON = "5min"

# Same thinning policy as future_narrative.py: one snapshot per 5-second
# bucket, with first + last always included.
THINNING_INTERVAL_SECS = 5


PROMPT = """You are an expert computer science teacher at Stanford University with decades of experience teaching. You will be given a series of snapshots in chronological order showing one student's intermediate work during their first {window_minutes} minutes working on a problem. 

Your task is the describe the student at a high level by explaining what misonceptions they have, what they understand clearly, and anything they resolved during the window. Focus on the student's conceptual understanding as revealed by their behavior in the snapshots, not on surface syntax or variable names. Only include claims that are directly supported by the snapshots. If there is no evidence for a claim, do not include it.

Specifically, you will produce a JSON object with the following structure:
{{
    "overview": string,  // a one-sentence high-level characterization of where this student stands at the end of the window
    "misconceptions": [   // a list of misconceptions revealed by the student's behavior in
                        // the snapshots, if any. Each misconception includes a claim and evidence.
        {{
            "claim": string,    // a one-sentence claim describing a misconception the student has
            "evidence": string  // one or two sentences pointing to specific behavior in the snapshots that supports the claim
        }},
        ...
    ],
    "clear_understandings": [   // a list of clear understandings revealed by the student's behavior in the snapshots, if any. Each understanding includes a claim and evidence.
        {{
            "claim": string,    // a one-sentence claim describing something the student understands clearly
            "evidence": string  // one or two sentences pointing to specific behavior in the snapshots that supports the claim
        }},
        ...
    ],
    "resolved_during_window": [ // a list of concepts that were misapplied or absent in EARLIER snapshots and were handled CORRECTLY by the END of the window, if any. Each includes a claim and evidence.
        {{
            "claim": string,    // a one-sentence claim describing a concept that was misapplied or absent in EARLIER snapshots and was handled CORRECTLY by the END of the window
            "evidence": string  // one or two sentences pointing to specific behavior in the snapshots that supports the claim, showing the transition from misapplication/absence to correct handling
        }},
        ...
    ]
}}

Your description will later be used by another teacher and it needs to be able to clearly identify this specific student as opposed to a general student working on the same assignment. 

HARD CONSTRAINTS:
- Output ONLY a JSON object with EXACTLY these four top-level keys: "overview", "misconceptions", "clear_understandings", "resolved_during_window". DO NOT include any prose, commentary, or explanation outside the JSON object. DO NOT include any keys other than these four.
- Arrays can be empty if the trace gives no direct evidence for that section. DO NOT pad. DO NOT assert anything you cannot point to in the trace.
- Conceptual content only. Do NOT quote variable names, function names, literal code tokens, syntax, indentation, formatting, or casing. Speak in plain teacher voice (e.g. "the student is comparing the running sum to the target" -- not "the variable s is compared to t").
- Do NOT mention anything for which the trace lacks direct evidence.

ASSIGNMENT THE STUDENT IS WORKING ON:
{assignment_brief}

STUDENT'S FIRST {window_minutes} MINUTES OF WORK (chronological intermediate snapshots; each is the code state at the indicated time-from-start):
{snapshots_block}
"""


SNAPSHOT_HEADER_TEMPLATE = """--- Snapshot {idx} of {total} (t = {seconds:.0f}s from start) ---
```
{code}
```
"""


def _thin_snapshots(snaps, interval_secs=THINNING_INTERVAL_SECS):
    """Keep one snapshot per interval_secs-second bucket. First + last always kept."""
    if not snaps:
        return []
    out = [snaps[0]]
    last_t = snaps[0]["seconds_from_start"]
    for s in snaps[1:]:
        if s["seconds_from_start"] >= last_t + interval_secs:
            out.append(s)
            last_t = s["seconds_from_start"]
    if out[-1] is not snaps[-1]:
        out.append(snaps[-1])
    return out


def _render_snapshots_block(snaps):
    parts = []
    for i, s in enumerate(snaps, start=1):
        parts.append(SNAPSHOT_HEADER_TEMPLATE.format(
            idx=i,
            total=len(snaps),
            seconds=s["seconds_from_start"],
            code=s["code"],
        ))
    return "\n".join(parts)


# --- Rendering JSON -> plain text -------------------------------------------
#
# The CPP candidate template renders `{text}`. We want a single string that
# preserves the structured-ness of the JSON, so we lay it out as labeled
# sections with bullet-list bodies. Empty sections render as "(none observed)"
# so the section header is always present (consistent surface for the critic).

_SECTION_TITLES = {
    "misconceptions":         "Misconceptions",
    "clear_understandings":   "Clear understandings",
    "resolved_during_window": "Resolved during the window",
}


def _render_section(title, items):
    if not items:
        return f"{title}:\n- (none observed)"
    bullets = []
    for it in items:
        claim = (it.get("claim") or "").strip()
        evidence = (it.get("evidence") or "").strip()
        if not claim:
            continue
        if evidence:
            bullets.append(f"- {claim} (evidence: {evidence})")
        else:
            bullets.append(f"- {claim}")
    if not bullets:
        return f"{title}:\n- (none observed)"
    return f"{title}:\n" + "\n".join(bullets)


def _render_text(structured):
    overview = (structured.get("overview") or "").strip()
    parts = [f"Overview: {overview}" if overview else "Overview: (no overview produced)"]
    for key in ("misconceptions", "clear_understandings", "resolved_during_window"):
        items = structured.get(key) or []
        if not isinstance(items, list):
            items = []
        parts.append(_render_section(_SECTION_TITLES[key], items))
    return "\n\n".join(parts)


# --- Schema validation -------------------------------------------------------

def _validate(structured):
    """Raise ValueError if the structured JSON doesn't match the schema.
    score.py / compute_future.py wraps callers in a 3-attempt retry that
    refreshes the LLM cache on each retry, so a bad parse self-corrects."""
    if not isinstance(structured, dict):
        raise ValueError(f"expected JSON object, got {type(structured).__name__}")
    required = {"overview", "misconceptions", "clear_understandings",
                "resolved_during_window"}
    missing = required - set(structured.keys())
    if missing:
        raise ValueError(f"missing required keys: {sorted(missing)}")
    if not isinstance(structured.get("overview"), str):
        raise ValueError("'overview' must be a string")
    for key in ("misconceptions", "clear_understandings", "resolved_during_window"):
        if not isinstance(structured.get(key), list):
            raise ValueError(f"'{key}' must be a JSON array")
        for i, it in enumerate(structured[key]):
            if not isinstance(it, dict):
                raise ValueError(f"'{key}'[{i}] must be an object with claim+evidence")
            if "claim" not in it or "evidence" not in it:
                raise ValueError(f"'{key}'[{i}] missing claim or evidence")


def compute(student, model):
    snaps = _raw_logs.load_window_snapshots(student, WINDOW_MINUTES)
    if not snaps:
        raise ValueError(
            f"student {student.get('user_id')}: no raw snapshots in first "
            f"{WINDOW_MINUTES} min"
        )

    shown = _thin_snapshots(snaps, THINNING_INTERVAL_SECS)

    brief = student.get("_assignment_brief")
    if not brief:
        raise ValueError(f"student {student.get('user_id')} missing _assignment_brief")

    prompt = PROMPT.format(
        window_minutes=WINDOW_MINUTES,
        assignment_brief=brief,
        snapshots_block=_render_snapshots_block(shown),
    )
    raw = llm.call(prompt, model=model)
    structured = parse_json_response(raw)
    _validate(structured)

    text = _render_text(structured)

    return {
        "text": text,
        "structured": structured,
        "horizon": HORIZON,
        "source": {
            "anchor_window_min": WINDOW_MINUTES,
            "n_raw_snapshots_in_window": len(snaps),
            "n_snapshots_shown_to_llm": len(shown),
            "first_ts": snaps[0]["ts"],
            "last_ts": snaps[-1]["ts"],
        },
    }
