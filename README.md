# scraping-101

reusable image scraping toolkit. three scripts, source-specific technique notes,
and a token manager. built for research corpus harvesting; extended per project.

## scripts

```bash
# grab any URL — HTML, IIIF, archive, anything
python scripts/web-grab.py <url> <output-folder>
python scripts/web-grab.py <url> <folder> --wayback        # archive.org fallback
python scripts/web-grab.py <url> <folder> --ua mobile       # desktop (default) | mobile | all
python scripts/web-grab.py --list urls.txt <folder>        # batch

# Wikimedia Commons — by category, file, or search
python scripts/commons-grab.py "Category:Maps_of_Paris" <folder>
python scripts/commons-grab.py "File:Snow-cholera-map-1.jpg" <folder>
python scripts/commons-grab.py --search "underground railway 1860" <folder> --max 30

# Openverse — Flickr, Met, Smithsonian, Rijksmuseum, 300+ more
python scripts/openverse-grab.py "coal mine survey diagram" <folder>
python scripts/openverse-grab.py "subway construction" <folder> --source flickr,met
```

## setup

```bash
pip install requests

# token setup (writes ~/.scraper-tokens, gitignored)
bash scripts/tokens.sh --init
# fill in ~/.scraper-tokens, then:
source scripts/tokens.sh
```

## techniques

- `techniques/iiif.md` — IIIF patterns for Rumsey, Gallica, Wellcome, LOC, NYPL, etc.
- `techniques/sources.md` — NASA/JPL, USGS, archive.org, Openverse, Cloudflare bypass

## user agents

`web-grab.py` picks a UA per host from `scripts/user-agents.json` (top real
desktop/mobile UAs, sticky per host, rotates only after a block). refresh it:

```bash
bash scripts/update-user-agents.sh
```

`commons-grab.py` and `openverse-grab.py` use a fixed, identifying UA instead —
those APIs' bot etiquette wants a real contact string, not a browser
impersonation. don't change that without a reason.

## resilience

- **backoff** — failures (403/429/503, connection errors) are tracked per
  host in `~/.scraper-state.json`, cross-run. a blocked host gets an
  increasing cooldown, and is skipped outright after 5 consecutive
  failures, until it succeeds again. plain 404s don't count — those are
  missing resources, not blocks.
- **referer** — `web-grab.py` sends a same-origin `Referer` by default;
  a lot of hotlink protection keys off that more than the UA.
- **run log** — every attempt (success or fail) is appended to
  `<output-folder>/run-log.jsonl`: host, status, UA, latency, error text.
  read it when a host is fighting you — the failure shape (immediate 403 vs.
  degrading after N requests, which UA got through) is usually diagnostic.

## philosophy

download everything; log the source. rights are a publication problem, not a
collection problem. `CREDITS.md` goes in every output folder.
