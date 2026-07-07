# IIIF — source-specific patterns

## always check info.json first

the manifest/canvas width is often wrong or represents a downsampled viewport.
the authoritative native resolution is in info.json:

```
https://{iiif-server}/iiif/2/{id}/info.json
```

look for `sizes` array or `width`/`height` at the top level. use the largest.

---

## Rumsey (David Rumsey Map Collection)

```
info.json:  https://iiif.davidrumsey.com/luna/servlet/iiif/{id}/info.json
download:   https://iiif.davidrumsey.com/luna/servlet/iiif/{id}/full/{width},/0/default.jpg
```

native widths often 10,000–25,000px. always grab native — Rumsey doesn't cap it.

---

## Gallica (BnF)

**TCP-blocked from Windows residential IPs.** run from Linux.

```
page image:  https://gallica.bnf.fr/iiif/ark:/12148/{ark}/f{N}/full/full/0/native.jpg
```

use `/full/full/` not `/full/max/` — max silently caps at ~1536px.
for periodicals, f{N} is the page index (f1 = cover, f2 = first inside page, etc.).

**workaround from Windows**: search Wikimedia Commons for the btv1b ARK suffix.
BnF content is frequently mirrored at full resolution. search for the ARK id
(e.g. "btv1b8454553t") on Commons.

---

## Wellcome Collection

```
https://iiif.wellcomecollection.org/image/{id}/full/max/0/default.jpg
```

`/max/` returns the largest available without specifying dimensions. IDs visible
in the item URL at wellcomecollection.org/works/{id}.

---

## LOC (Library of Congress)

```
info.json:  https://tile.loc.gov/image-services/iiif/{id}/info.json
download:   https://tile.loc.gov/image-services/iiif/{id}/full/{width},/0/default.jpg
```

do NOT use `/full/pct:100/` — it silently caps. explicit pixel width from
info.json is required for full resolution.

item pages (loc.gov/item/...) are Cloudflare-blocked to automation. use the
tile server directly.

---

## SMG (Science Museum Group)

```
https://coimages.sciencemuseumgroup.org.uk/images/{id}/large_{filename}.jpg
```

or via IIIF: `/full/max/` caps around ~3,500px without auth.

---

## e-rara (ETH-Bibliothek / Swiss libraries)

IIIF v2. explicit native width works. fold-out plates identifiable by landscape
aspect ratio in the manifest (most pages are portrait).

---

## Heidelberg (digi.ub.uni-heidelberg.de)

IIIF v2. works cleanly. large PDFs and plate scans accessible via standard paths.

---

## NYPL Digital Collections

```
https://iiif.nypl.org/iiif/2/{item_id}/full/max/0/default.jpg
```

works without auth. item IDs from digitalcollections.nypl.org page source or URL.

---

## quick-reference cheat sheet

| source | pattern | max res | auth needed |
|--------|---------|---------|-------------|
| Rumsey | /full/{width},/ | native (~20k px) | no |
| Gallica | /full/full/0/native.jpg | native | Linux only |
| Wellcome | /full/max/ | full | no |
| LOC tile server | /full/{width},/ | native | no |
| SMG | /full/max/ | ~3500px | no |
| NYPL | /full/max/ | full | no |
| Heidelberg | standard IIIF v2 | full | no |
