# source-specific patterns

## NASA / JPL

**photojournal.jpl.nasa.gov is dead** — all /jpeg/ and /tiff/ paths return an
HTML single-page app regardless of filename. do not use.

**NASA Image and Video Library** (working):
```
search:   https://images-api.nasa.gov/search?q={PIA_ID}
download: https://images-assets.nasa.gov/image/{PIA_ID}/{PIA_ID}~orig.jpg
```

**NASA Science CDN** (for TIFF masters):
```
https://assets.science.nasa.gov/content/dam/science/psd/photojournal/pia/pia{NN}/{pia_lower}/{PIA_ID}.tif
```
where `pia{NN}` = first two digits (PIA25313 → pia25), `{pia_lower}` = full id lowercased (pia25313).

**NASA SVS** (Scientific Visualization Studio) — still works:
```
https://svs.gsfc.nasa.gov/{number}/
```
browse the vis/ subdirectory for TIF frames. good for animation stills and data maps.

---

## USGS

always use `pubs.usgs.gov` — `pubsdata.usgs.gov` DNS is dead.

```
SIM:  https://pubs.usgs.gov/sim/{number}/
DS:   https://pubs.usgs.gov/ds/{number}/
```

PDF is usually at `pdf/SIM{number}.pdf` (capitalized, in a `/pdf/` subdir).

---

## archive.org

```
direct download:  https://archive.org/download/{id}/{filename}
file manifest:    https://archive.org/download/{id}/{id}_files.xml
```

BookReader API for individual pages at full resolution:
```
https://{server}/BookReader/BookReaderImages.php?id={id}&itemPath={path}&server={server}&format=jpg&scale=1&page=n{N}
```
scale=1 gives ~4000×5700px for large folios. find {server}/{itemPath} in the
item's JSON at `https://archive.org/metadata/{id}`.

---

## Wikimedia Commons

direct file download at original resolution:
```
https://commons.wikimedia.org/wiki/Special:FilePath/{filename}
```

or via API for metadata (better for bulk):
```
https://commons.wikimedia.org/w/api.php?action=query&titles=File:{name}&prop=imageinfo&iiprop=url|size&format=json
```

rate limit: ~5–10 direct downloads before 429. use thumbnails for bulk:
```
https://commons.wikimedia.org/wiki/Special:FilePath/{filename}?width=1920
```

---

## Openverse

aggregates Flickr, Met, Smithsonian, Rijksmuseum, Cleveland, Brooklyn Museum,
europeana, NASA, NYPL, LOC, digitalcommonwealth, and 300+ more.

see `scripts/openverse-grab.py` and `scripts/tokens.sh --init` for setup.

anonymous: 100 req/hr. authenticated: 10,000 req/hr.

useful `--source` filter values:
`flickr`, `met`, `smithsonian`, `rijksmuseum`, `clevelandmuseum`,
`brooklynmuseum`, `europeana`, `nasa`, `digitalcommonwealth`, `nypl`, `loc`,
`wikimedia`, `sciencemuseum`

---

## Cloudflare-gated sites

picryl.com, geographicus.com, transitmap.net, and others return 403 to standard
Python/curl. options:

1. `web-grab.py` with UA rotation — sometimes breaks through on first or second UA
2. `web-grab.py --wayback` — tries archive.org snapshot of the URL
3. Run from a different IP/machine (residential Windows IPs blocked more aggressively)
4. Manual browser download as last resort

---

## ResearchGate / academia.edu

403 to all automation. `web-grab.py` UA rotation sometimes works for figure images
embedded in the page (og:image). if blocked, manual right-click is the only option.
