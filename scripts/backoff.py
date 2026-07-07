#!/usr/bin/env python3
"""backoff.py — persistent per-host backoff, shared across scraper-101 scripts and runs.

state lives in ~/.scraper-state.json, outside the repo. this is deliberate:
a host that 429'd five minutes ago in one script invocation should still be
backed off if an agent re-runs the same or a different script against it a
minute later. per-process retry (urllib3's Retry/backoff_factor) doesn't
survive across invocations; this does.

usage:
    host = urlparse(url).hostname
    if backoff.should_skip(host):
        ... skip, log, move on ...
    wait = backoff.wait_for(host)
    if wait:
        time.sleep(wait)
    try:
        r = session.get(url)
        r.raise_for_status()
        backoff.record_success(host)
    except requests.HTTPError as e:
        retry_after = e.response.headers.get('Retry-After') if e.response else None
        backoff.record_failure(host, retry_after=float(retry_after) if retry_after else None)
"""
import json, time
from pathlib import Path

STATE_FILE = Path.home() / '.scraper-state.json'

MAX_BACKOFF = 300   # cap exponential backoff at 5 minutes
SKIP_AFTER = 5       # consecutive failures before caller should stop trying this host


def _load():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding='utf-8'))
        except Exception:
            pass
    return {}


def _save(state):
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding='utf-8')


def record_success(host):
    state = _load()
    if state.pop(host, None) is not None:
        _save(state)


def record_failure(host, retry_after=None):
    state = _load()
    entry = state.get(host, {'fails': 0})
    entry['fails'] = entry.get('fails', 0) + 1
    entry['last_fail'] = time.time()
    if retry_after:
        entry['retry_after'] = time.time() + min(retry_after, MAX_BACKOFF * 10)
    state[host] = entry
    _save(state)
    return entry['fails']


def wait_for(host):
    """seconds the caller should sleep before hitting this host again. 0 if clear."""
    entry = _load().get(host)
    if not entry:
        return 0
    now = time.time()
    if entry.get('retry_after', 0) > now:
        return entry['retry_after'] - now
    fails = min(entry.get('fails', 0), 20)  # cap exponent, not just the result
    if fails == 0:
        return 0
    elapsed = now - entry.get('last_fail', now)
    return max(0.0, min(2 ** fails, MAX_BACKOFF) - elapsed)


def should_skip(host):
    return _load().get(host, {}).get('fails', 0) >= SKIP_AFTER


# --- shared classifier for requests.HTTPError / connection exceptions ---

BLOCK_STATUSES = {403, 429, 503}  # a block/rate-limit, not a genuinely missing resource

def is_block_signal(exc):
    resp = getattr(exc, 'response', None)
    if resp is not None:
        return resp.status_code in BLOCK_STATUSES
    return True  # no response object -- connection-level failure (timeout, reset, DNS)

def retry_after_of(exc):
    resp = getattr(exc, 'response', None)
    if resp is None:
        return None
    ra = resp.headers.get('Retry-After')
    try:
        return float(ra) if ra else None
    except ValueError:
        return None

def status_of(exc):
    resp = getattr(exc, 'response', None)
    return resp.status_code if resp is not None else None
