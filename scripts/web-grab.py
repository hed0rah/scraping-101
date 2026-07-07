#!/usr/bin/env python3
"""web-grab.py — grab any URL to a folder. rights deferred.

    web-grab.py <url> <folder>
    web-grab.py --list urls.txt <folder>
    web-grab.py <url> <folder> --wayback        # archive.org fallback
    web-grab.py <url> <folder> --name slug.jpg  # force filename
    web-grab.py <url> <folder> --ua mobile      # desktop (default) | mobile | all

UA is picked sticky-per-host from scripts/user_agents.py (rotates only after
a failed attempt on that host, not per-request) — see that module for why.

failures are tracked cross-run in ~/.scraper-state.json (scripts/backoff.py):
a host that's currently blocked stays backed off even across separate
invocations, and gets skipped outright after repeated consecutive failures.
"""
import argparse, hashlib, re, sys, time
from pathlib import Path
from urllib.parse import urlparse, quote

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from user_agents import UAPool
import backoff
import runlog

MEDIA_EXTS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.gif', '.webp', '.pdf', '.svg'}
MIME_EXT = {
    'image/jpeg': '.jpg', 'image/png': '.png', 'image/tiff': '.tif',
    'image/gif': '.gif', 'image/webp': '.webp', 'application/pdf': '.pdf',
    'image/svg+xml': '.svg',
}

def make_session(ua):
    s = requests.Session()
    retry = Retry(total=3, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
    s.mount('https://', HTTPAdapter(max_retries=retry))
    s.mount('http://', HTTPAdapter(max_retries=retry))
    s.headers.update({
        'User-Agent': ua,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'DNT': '1',
    })
    return s

def referer_for(url):
    """same-origin referer — the default heuristic hotlink protection checks for."""
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}/"

is_block_signal = backoff.is_block_signal
retry_after_of = backoff.retry_after_of
status_of = backoff.status_of

def ext_from(r, url):
    ct = r.headers.get('Content-Type', '').split(';')[0].strip()
    if ct in MIME_EXT:
        return MIME_EXT[ct]
    suf = Path(urlparse(url).path).suffix.lower()
    return suf if suf in MEDIA_EXTS else '.bin'

def media_from_html(html):
    """extract candidate media URLs from an HTML page, best-guess ordering."""
    seen, out = set(), []
    def add(u):
        u = u.strip()
        if u and u not in seen:
            seen.add(u); out.append(u)

    # og/twitter meta first (usually the canonical hero image)
    for pat in [
        r'<meta[^>]+(?:property|name)=["\'](?:og|twitter):image["\'][^>]+content=["\'](https?://[^"\']+)["\']',
        r'<meta[^>]+content=["\'](https?://[^"\']+)["\'][^>]+(?:property|name)=["\'](?:og|twitter):image["\']',
    ]:
        for m in re.finditer(pat, html, re.I): add(m.group(1))

    # direct media links in src/href/data-src
    ext_pat = '|'.join(re.escape(e) for e in MEDIA_EXTS)
    for m in re.finditer(
        rf'(?:href|src|data-src)=["\'](https?://[^"\']+(?:{ext_pat})[^"\']*)["\']', html, re.I
    ):
        add(m.group(1))

    # any bare URL ending in a media extension
    for m in re.finditer(rf'(https?://[^\s"\'<>]+(?:{ext_pat})[^\s"\'<>]*)', html, re.I):
        add(m.group(1))

    return out

def wayback(url):
    try:
        r = requests.get(
            f"https://archive.org/wayback/available?url={quote(url, safe='')}",
            timeout=10,
        )
        snap = r.json().get('archived_snapshots', {}).get('closest', {})
        if snap.get('available'):
            return snap['url']
    except Exception:
        pass
    return None

JUNK_HASHES_FILE = Path(__file__).parent / 'junk-hashes.txt'

def load_junk_hashes():
    if not JUNK_HASHES_FILE.exists():
        return set()
    hashes = set()
    for line in JUNK_HASHES_FILE.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            hashes.add(line.split()[0])
    return hashes

JUNK_HASHES = load_junk_hashes()

def is_junk(path):
    if not JUNK_HASHES:
        return False
    h = hashlib.md5(Path(path).read_bytes()).hexdigest()
    return h if h in JUNK_HASHES else False

def has_content(folder):
    return any(
        f.stat().st_size > 2048
        for f in Path(folder).iterdir()
        if f.name != 'CREDITS.md' and not f.name.endswith('.md')
    )

def grab(url, folder, name=None, use_wayback=False, pool=None):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    if out.exists() and list(out.iterdir()) and has_content(out):
        print(f"  skip: {out.name} already has content")
        return True

    def fetch(u, s, referer):
        print(f"  GET {u[:90]}")
        r = s.get(u, timeout=45, stream=True, headers={'Referer': referer})
        r.raise_for_status()
        if 'html' in r.headers.get('Content-Type', '').lower():
            candidates = media_from_html(r.text)
            for c in candidates[:6]:
                print(f"    found: {c[:70]}")
                try:
                    r2 = s.get(c, timeout=45, stream=True, headers={'Referer': u})
                    r2.raise_for_status()
                    if 'html' not in r2.headers.get('Content-Type', '').lower():
                        return r2, c
                except Exception:
                    continue
            return None, None
        return r, u

    host = urlparse(url).hostname or ''

    if backoff.should_skip(host):
        print(f"  SKIP: {host} in cooldown after repeated failures (see ~/.scraper-state.json)")
        _write_credits(out, url, note=f"skipped -- {host} backed off after repeated recent failures")
        return False

    wait = backoff.wait_for(host)
    if wait > 1:
        print(f"  waiting {wait:.0f}s -- {host} backoff in effect")
        time.sleep(wait)

    def attempt(u, s, ua, ref_host):
        """one fetch attempt, timed and logged regardless of outcome."""
        t0 = time.monotonic()
        try:
            result = fetch(u, s, referer_for(u))
            runlog.log(out, u, ref_host, 'ok', ua=ua, elapsed=time.monotonic() - t0)
            return result, None
        except Exception as e:
            elapsed = time.monotonic() - t0
            runlog.log(out, u, ref_host, 'fail', status=status_of(e), ua=ua,
                       note=str(e)[:200], elapsed=elapsed)
            return (None, None), e

    ua0 = pool.get(host)
    s = make_session(ua0)
    r, final = None, None
    tried = [url]

    (r, final), e = attempt(url, s, ua0, host)
    if e is not None:
        print(f"  failed ({e})")
        if is_block_signal(e):
            backoff.record_failure(host, retry_after=retry_after_of(e))

    if r is None:
        # block/failure on this host — rotate its UA and retry once
        ua1 = pool.rotate(host)
        (r, final), e = attempt(url, make_session(ua1), ua1, host)
        if e is not None and is_block_signal(e):
            backoff.record_failure(host, retry_after=retry_after_of(e))

    if r is None and use_wayback:
        wb = wayback(url)
        if wb:
            tried.append(wb)
            print(f"  trying wayback: {wb[:70]}")
            wb_host = urlparse(wb).hostname or ''
            ua2 = pool.get(wb_host)
            (r, final), e = attempt(wb, make_session(ua2), ua2, wb_host)
            if e is not None:
                print(f"  wayback failed ({e})")
                if is_block_signal(e):
                    backoff.record_failure(wb_host, retry_after=retry_after_of(e))

    if r is None:
        print(f"  FAIL: all attempts exhausted")
        _write_credits(out, url, tried=tried, note="download failed -- manual required")
        return False

    backoff.record_success(host)

    ext = ext_from(r, final)
    if name:
        fname = name if Path(name).suffix else name + ext
    else:
        stem = re.sub(r'[^\w\-]', '_', Path(urlparse(final).path).stem or 'download')[:80]
        fname = stem + ext

    dest = out / fname
    size = 0
    with open(dest, 'wb') as f:
        for chunk in r.iter_content(65536):
            f.write(chunk); size += len(chunk)

    print(f"  saved {fname} ({size:,} bytes)")
    junk_hash = is_junk(dest)
    if junk_hash:
        dest.unlink()
        print(f"  JUNK: {fname} is a known placeholder ({junk_hash[:8]}...) — deleted")
        _write_credits(out, url, tried=tried, note=f"junk detected: MD5 {junk_hash} matches known placeholder; add real URL to junk-hashes.txt if you want to block it everywhere")
        return False
    _write_credits(out, url, final_url=final, filename=fname, size=size, tried=tried)
    return True

def _write_credits(folder, source_url, final_url=None, filename=None, size=None, tried=None, note=None):
    lines = [f"Source: {source_url}"]
    if final_url and final_url != source_url:
        lines.append(f"Resolved: {final_url}")
    if filename:
        lines.append(f"File: {filename}")
    if size:
        lines.append(f"Size: {size:,} bytes")
    if tried and len(tried) > 1:
        lines.append(f"Tried: {'; '.join(tried)}")
    lines.append("Rights: TBD — downloaded for research")
    if note:
        lines.append(f"Note: {note}")
    (Path(folder) / 'CREDITS.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('url', nargs='?')
    ap.add_argument('folder', nargs='?')
    ap.add_argument('--list', metavar='FILE', help='file with one URL per line')
    ap.add_argument('--wayback', action='store_true', help='try archive.org on failure')
    ap.add_argument('--name', metavar='FILENAME', help='force output filename')
    ap.add_argument('--ua', choices=['desktop', 'mobile', 'all'], default='desktop',
                     help='UA pool to draw from (default: desktop)')
    args = ap.parse_args()

    if args.list:
        urls = [u.strip() for u in Path(args.list).read_text().splitlines()
                if u.strip() and not u.startswith('#')]
    elif args.url:
        urls = [args.url]
    else:
        ap.print_help(); sys.exit(1)

    if not args.folder:
        ap.print_help(); sys.exit(1)

    pool = UAPool(args.ua)
    for i, url in enumerate(urls):
        print(f"\n[{i+1}/{len(urls)}] {url}")
        grab(url, args.folder,
             name=args.name if len(urls) == 1 else None,
             use_wayback=args.wayback,
             pool=pool)
        if i < len(urls) - 1:
            time.sleep(1.5)

if __name__ == '__main__':
    main()
