#!/usr/bin/env python3
"""user_agents.py — shared UA pool for scraper-101 scripts.

sticky-per-host rotation: a host gets one UA and keeps it across requests.
call .rotate(host) only after a block (403/429) — rotating on every request
looks more like a bot farm than a stable one, not less.

cache is scripts/user-agents.json (top real-world desktop/mobile UAs from
github.com/microlinkhq/top-user-agents, refreshed via update-user-agents.sh).
falls back to a small static list if the cache is missing.

use this pool for sites you're disguising from (Cloudflare, generic anti-bot
403s) — see web-grab.py. for API endpoints with a bot etiquette policy
(Wikimedia, Openverse), use a real static identifying UA instead — see
commons-grab.py / openverse-grab.py. spoofing a browser at an API that asks
bots to self-identify gets you blocked harder, not less.
"""
import json, random
from pathlib import Path

CACHE_FILE = Path(__file__).parent / 'user-agents.json'

FALLBACK = {
    "desktop": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64; rv:126.0) Gecko/20100101 Firefox/126.0",
    ],
    "mobile": [
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
        "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Mobile Safari/537.36",
    ],
}


def _load(kind):
    if CACHE_FILE.exists():
        try:
            data = json.loads(CACHE_FILE.read_text(encoding='utf-8'))
            pool = (data.get('desktop', []) + data.get('mobile', [])) if kind == 'all' \
                else data.get(kind, [])
            if pool:
                return pool
        except Exception:
            pass
    return (FALLBACK['desktop'] + FALLBACK['mobile']) if kind == 'all' \
        else FALLBACK.get(kind, FALLBACK['desktop'])


class UAPool:
    """sticky-per-host UA picker. same UA for a host until .rotate(host) is called."""

    def __init__(self, kind='desktop'):
        self.kind = kind
        self.pool = _load(kind)
        self._assigned = {}  # host -> ua

    def get(self, host):
        if host not in self._assigned:
            self._assigned[host] = random.choice(self.pool)
        return self._assigned[host]

    def rotate(self, host):
        current = self._assigned.get(host)
        choices = [u for u in self.pool if u != current] or self.pool
        self._assigned[host] = random.choice(choices)
        return self._assigned[host]
