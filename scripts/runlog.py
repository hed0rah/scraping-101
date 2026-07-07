#!/usr/bin/env python3
"""runlog.py — append-only, structured per-request log for post-mortem analysis.

writes one JSON object per line to <output-folder>/run-log.jsonl. the point
isn't human monitoring — it's giving an LLM (or a future you) enough detail
to spot the pattern after the fact: which host degraded partway through a
run, what status/UA/referer combination worked vs. didn't, whether a block
was immediate or crept in after N requests. thin per-file notes in
CREDITS.md don't capture that shape; a full run does.

log everything -- successes included -- so failures can be read in context
(what worked right before/after) instead of in isolation.
"""
import json, time
from pathlib import Path


def path_for(folder):
    return Path(folder) / 'run-log.jsonl'


def log(folder, url, host, outcome, status=None, ua=None, note=None, elapsed=None):
    """outcome: 'ok' | 'fail' | 'skip'. status is the HTTP status code if any."""
    entry = {
        'ts': time.time(),
        'host': host,
        'url': url,
        'outcome': outcome,
    }
    if status is not None:
        entry['status'] = status
    if ua is not None:
        entry['ua'] = ua
    if elapsed is not None:
        entry['elapsed_ms'] = round(elapsed * 1000)
    if note:
        entry['note'] = note
    with open(path_for(folder), 'a', encoding='utf-8') as f:
        f.write(json.dumps(entry) + '\n')
