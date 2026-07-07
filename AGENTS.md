# AGENTS.md — environment and conventions for AI agents working in this repo

## shell environment

- **OS**: Windows 11
- **primary shell**: Git Bash (POSIX sh via mingw64) — `git push`, `curl`, `python`, etc. all work from Git Bash
- **path style**: forward slashes in bash (`~/PROJECTZ/scraping-101`), backslashes only in Windows-native contexts
- **python**: `python` (not `python3`) on this machine
- `cargo` is not on PATH in bash — not relevant to this repo

## repo layout

```
scripts/          — the three grab scripts + token manager + junk blocklist
  web-grab.py     — any-URL grabber with HTML extraction, wayback fallback, junk detection
  commons-grab.py — Wikimedia Commons by category / file / search
  openverse-grab.py — Openverse (Flickr, Met, Smithsonian, 300+ sources)
  tokens.sh       — credential manager; reads from ~/.scraper-tokens (gitignored)
  junk-hashes.txt — MD5 blocklist of known placeholder images sites serve to bots
  user_agents.py  — shared UA pool (sticky-per-host, rotate-on-block)
  user-agents.json — cached top desktop/mobile UAs, refresh with update-user-agents.sh
  update-user-agents.sh — pulls current UA list from microlinkhq/top-user-agents
  backoff.py      — cross-run per-host backoff/skip state (~/.scraper-state.json)
  runlog.py       — per-request JSONL log (<output-folder>/run-log.jsonl) for post-mortem
techniques/
  iiif.md         — IIIF patterns for Rumsey, Gallica, Wellcome, LOC, NYPL, etc.
  sources.md      — NASA/JPL, USGS, archive.org, Openverse, Cloudflare bypass
```

## conventions

- no hardcoded tokens or API keys anywhere in the repo
- credentials go in `~/.scraper-tokens` (see `scripts/tokens.sh --init`)
- `junk-hashes.txt`: add new MD5s here when you catch a site serving a logo/card/favicon to the scraper instead of real content
- all scripts write a `CREDITS.md` to the output folder automatically
- commons-grab.py enforces sequential-only runs itself via `~/.scraper-commons.lock` — concurrent pulls trigger Wikimedia 429s even with the correct UA
- UA policy: `web-grab.py` rotates through real browser UAs (anti-bot sites expect a browser). `commons-grab.py` / `openverse-grab.py` use a fixed identifying UA (API etiquette expects a real contact string, not impersonation). don't swap these without a reason.
- all three grab scripts share `backoff.py`'s block classifier: 403/429/503 and connection-level failures count as blocks (feeds cross-run backoff in `~/.scraper-state.json`); 404/410/400 don't — those mean the resource is missing, not that the host is blocking you. keep that distinction if you touch retry logic.
- `run-log.jsonl` (per output folder, gitignored) records every attempt — host, status, UA, timing, error text. read it before guessing at a workaround for a stubborn host; the pattern (immediate block vs. degrading after N requests, which UA/status combo) is usually in there already.

## commit style

conventional commits where applicable. no Co-Authored-By trailers.
commit as: `18272116+hed0rah@users.noreply.github.com`
