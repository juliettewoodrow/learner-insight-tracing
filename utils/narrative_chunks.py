"""
utils/narrative_chunks.py -- split a preprocessed narrative into N
roughly-equal-size chunks at event boundaries.

Why not split by calendar day: calendar-day splits are pathological when a
student has 1 active day + N idle days. We saw this in the 2026-05-19 markov
smoke -- a 2-day CS109 narrative got cut 1+1 with one chunk basically empty.
Chunking by *event-density* (timestamped activity lines) gives every chunk
comparable LLM-relevant content.

Definition of an "event": any line that begins with a `[HH:MM:SS]` timestamp
(visits, working-on, submissions). Each event runs from its timestamp line
to right before the next timestamp line, so the code block + any text that
follows it stay with their event.

Chunking rule: count total body chars, target chunk_size = total / N, walk
events in order, append each event to the current chunk until adding the
next would exceed the cumulative target; then start a new chunk. Greedy --
chunks won't be exactly equal, but close.

Each chunk's "text" is `header + chunk_body` so the LLM has the student-id
banner and the period-of-history line for context, regardless of which chunk
it's looking at.

Returned: list of (chunk_text, n_events_in_chunk, char_count) plus a
split_info dict the method can stash in its per-uid record.
"""

import re


# Day marker = `--- YYYY-MM-DD ---` at start of line. The first day marker
# is the end of the header.
DAY_MARKER_RE = re.compile(r"(?m)^--- (\d{4}-\d{2}-\d{2}) ---\s*$")

# An event starts with a `[HH:MM:SS]` timestamp at the start of a line.
EVENT_START_RE = re.compile(r"(?m)^\[\d{2}:\d{2}:\d{2}\]")


def _header_end(narrative):
    """Return the char index where the body starts (first day marker), or
    len(narrative) if no day marker exists."""
    m = DAY_MARKER_RE.search(narrative)
    return m.start() if m else len(narrative)


def _parse_events(body):
    """Walk the body and return a list of (start_in_body, text) event tuples.

    Anything before the first event timestamp is dropped (it would just be
    day markers and blank lines; chunks include the header separately and a
    `--- YYYY-MM-DD ---` line inside a chunk body is harmless).

    Day-marker lines that appear between events stay attached to the event
    they precede -- this preserves the day context for that event without
    requiring us to track day boundaries separately.
    """
    matches = list(EVENT_START_RE.finditer(body))
    if not matches:
        return []
    events = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        # Pull back to include any day-marker / blank lines that immediately
        # precede this event (between prev_end and start), so the day context
        # for this event is preserved.
        if events:
            prev_end_in_body = events[-1][0] + len(events[-1][1])
            preface = body[prev_end_in_body:start]
        else:
            preface = body[:start]
        events.append((start - len(preface), preface + body[start:end]))
    return events


def chunk_narrative(narrative, n_chunks=4):
    """Split `narrative` into `n_chunks` chunks at event boundaries.

    Returns (chunks, split_info) where:
      - chunks is a list of dicts: {"text", "n_events", "char_count"}
      - split_info has {"n_events_total", "n_chunks_produced", "target_chunk_chars"}

    chunks may be shorter than n_chunks if the narrative has fewer than
    n_chunks events. Caller is responsible for skipping those students.

    Each chunk's "text" is `header + chunk_body`, so it's self-contained for
    the LLM. The header includes the student-id banner and the activity-period
    line that handle_data/preprocess.py writes.
    """
    h_end = _header_end(narrative)
    header = narrative[:h_end]
    body = narrative[h_end:]

    events = _parse_events(body)
    n_events_total = len(events)

    if n_events_total == 0:
        return [], {"n_events_total": 0, "n_chunks_produced": 0,
                    "target_chunk_chars": 0}

    if n_events_total < n_chunks:
        # Not enough events to split. Caller will skip.
        return [], {"n_events_total": n_events_total, "n_chunks_produced": 0,
                    "target_chunk_chars": 0}

    total_body_chars = sum(len(text) for _, text in events)
    target = total_body_chars / n_chunks

    chunks = []
    cur_events = []
    cur_chars = 0
    chunks_left = n_chunks
    for i, (_, text) in enumerate(events):
        cur_events.append(text)
        cur_chars += len(text)
        # Boundary check: have we reached the target AND do we still have
        # events left to fill the remaining chunks? Always reserve at least 1
        # event per remaining chunk so the last chunks don't end up empty.
        events_remaining = n_events_total - (i + 1)
        chunks_after_this = chunks_left - 1
        if (cur_chars >= target and chunks_after_this > 0
                and events_remaining >= chunks_after_this):
            chunks.append({
                "text": header + "".join(cur_events),
                "n_events": len(cur_events),
                "char_count": cur_chars,
            })
            cur_events = []
            cur_chars = 0
            chunks_left -= 1

    # Flush remainder into the last chunk.
    if cur_events:
        chunks.append({
            "text": header + "".join(cur_events),
            "n_events": len(cur_events),
            "char_count": cur_chars,
        })

    return chunks, {
        "n_events_total": n_events_total,
        "n_chunks_produced": len(chunks),
        "target_chunk_chars": int(target),
        "chunk_events": [c["n_events"] for c in chunks],
        "chunk_chars": [c["char_count"] for c in chunks],
    }
