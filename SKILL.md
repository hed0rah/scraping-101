---
name: scraping-101
description: Grab images/media for a research corpus — arbitrary URLs, Wikimedia Commons, Openverse. Use for large scraping passes that need per-file rights tracking, IIIF max-resolution handling, and anti-bot fallbacks. Not for one-off single-image downloads (just curl it).
---

# scraping-101

reusable image-scraping toolkit. three grab scripts, source-specific technique
notes, a token manager, a UA pool. built from lessons in prior research
corpus-building passes.

## decide which script

- **known source (Commons, Openverse)** → use that script, not `web-grab.py`.
  they use the source's API/search, which is faster and gets structured
  metadata (license, dimensions, author) for free.
- **arbitrary URL, IIIF endpoint, or unknown site** → `web-grab.py`.
- **site returns 403 / blocks scripted requests** → `web-grab.py --wayback`,
  or check `techniques/sources.md` for a known Cloudflare workaround.
- **IIIF image server** → read `techniques/iiif.md` first. thumbnail/manifest
  resolution is frequently wrong; the real native size is in `info.json`.

## before a large pass

1. read `techniques/sources.md` and `techniques/iiif.md` for the target —
   check for known dead endpoints, resolution caps, or auth requirements.
2. `bash scripts/tokens.sh --init` once, fill in `~/.scraper-tokens`, then
   `source scripts/tokens.sh` if using Openverse authenticated mode.
3. run `commons-grab.py` categories sequentially — concurrent pulls trigger
   Wikimedia 429s regardless of UA.
4. every script writes `CREDITS.md` to the output folder automatically.
   don't skip or delete it — it's the only rights/provenance record.
5. if a site serves a placeholder image (logo, "no image available" card) to
   the scraper, `web-grab.py` catches known ones via `scripts/junk-hashes.txt`.
   if a new one slips through, add its MD5 to that file.
6. if a host is fighting you, read `<folder>/run-log.jsonl` before guessing —
   it has every attempt (status, UA, latency, error) and usually shows the
   failure shape directly: immediate 403 vs. degrading after N requests,
   which UA got through. `~/.scraper-state.json` shows current per-host
   cooldown state if `web-grab.py` is skipping a host outright.

## scripts

```bash
python scripts/web-grab.py <url> <folder>
python scripts/web-grab.py <url> <folder> --wayback
python scripts/web-grab.py --list urls.txt <folder>
python scripts/web-grab.py <url> <folder> --ua mobile   # desktop (default) | mobile | all

python scripts/commons-grab.py "Category:X" <folder>
python scripts/commons-grab.py "File:X.jpg" <folder>
python scripts/commons-grab.py --search "query" <folder> --max 30

python scripts/openverse-grab.py "query" <folder>
python scripts/openverse-grab.py "query" <folder> --source flickr,met
```

full flag reference: `README.md`. environment/conventions for agents working
in this repo: `AGENTS.md`.

## philosophy

download everything; log the source. rights are a publication problem, not a
collection problem. don't filter at collection time — filter later, once you
know what you actually need.
