#!/usr/bin/env python3
"""commons-grab.py — grab from Wikimedia Commons by category, file, or search.

    commons-grab.py "Category:Maps_of_the_Paris_Métro" <folder>
    commons-grab.py "File:Paris_metro_1908.jpg" <folder>
    commons-grab.py --search "pneumatic dispatch tube diagram" <folder>
    commons-grab.py --search "underground railway" <folder> --max 30 --min-px 500000
"""
import argparse, os, re, sys, time
from pathlib import Path
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import backoff

API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia's bot etiquette wants a real, static, identifying UA — not a
# rotated browser impersonation. see scripts/user_agents.py for why this
# differs from web-grab.py's approach.
UA  = "scraping-101/1.0 (https://github.com/hed0rah/scraping-101; research image corpus) python-requests/2"

LOCK_FILE = Path.home() / '.scraper-commons.lock'


def make_session():
    s = requests.Session()
    retry = Retry(total=3, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
    s.mount('https://', HTTPAdapter(max_retries=retry))
    s.mount('http://', HTTPAdapter(max_retries=retry))
    s.headers['User-Agent'] = UA
    return s


def acquire_lock():
    """concurrent commons-grab.py runs trigger Wikimedia 429s even with the
    correct UA -- enforce sequential-only instead of relying on AGENTS.md."""
    try:
        fd = os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except FileExistsError:
        return False


def release_lock():
    try:
        LOCK_FILE.unlink()
    except FileNotFoundError:
        pass


def _host_get(url, s, params=None, timeout=20, stream=False):
    host = urlparse(url).hostname
    if backoff.should_skip(host):
        raise RuntimeError(f"{host} in cooldown after repeated failures (see ~/.scraper-state.json)")
    wait = backoff.wait_for(host)
    if wait > 1:
        time.sleep(wait)
    try:
        r = s.get(url, params=params, timeout=timeout, stream=stream)
        r.raise_for_status()
    except requests.exceptions.RequestException as e:
        if backoff.is_block_signal(e):
            backoff.record_failure(host, retry_after=backoff.retry_after_of(e))
        raise
    backoff.record_success(host)
    return r


def api(params, s):
    params.setdefault('format', 'json')
    return _host_get(API, s, params=params).json()


def file_info(titles, s):
    """batch imageinfo for up to 20 File: titles at once."""
    data = api({
        'action': 'query', 'titles': '|'.join(titles),
        'prop': 'imageinfo',
        'iiprop': 'url|size|extmetadata',
    }, s)
    out = []
    for page in data.get('query', {}).get('pages', {}).values():
        ii = page.get('imageinfo', [{}])[0]
        if not ii.get('url'):
            continue
        meta = ii.get('extmetadata', {})
        def mval(k): return re.sub('<[^>]+>', '', meta.get(k, {}).get('value', '') or '')
        out.append({
            'title': page.get('title', ''),
            'url':   ii['url'],
            'w': ii.get('width', 0), 'h': ii.get('height', 0),
            'size':  ii.get('size', 0),
            'px':    ii.get('width', 0) * ii.get('height', 0),
            'license': mval('LicenseShortName') or 'unknown',
            'author':  mval('Artist') or 'unknown',
            'desc':    mval('ImageDescription'),
        })
    return out


def category_files(cat, s, limit=500):
    cat = cat if cat.startswith('Category:') else 'Category:' + cat
    params = {'action': 'query', 'list': 'categorymembers',
              'cmtitle': cat, 'cmtype': 'file', 'cmlimit': 50}
    n = 0
    while n < limit:
        data = api(params, s)
        for m in data.get('query', {}).get('categorymembers', []):
            yield m['title']; n += 1
            if n >= limit: return
        cont = data.get('continue', {}).get('cmcontinue')
        if not cont: break
        params['cmcontinue'] = cont
        time.sleep(0.3)


def search_files(query, s, limit=50):
    data = api({'action': 'query', 'list': 'search',
                'srsearch': f'filetype:bitmap|drawing {query}',
                'srnamespace': 6, 'srlimit': min(limit, 50)}, s)
    for r in data.get('query', {}).get('search', []):
        yield r['title']


def has_content(folder):
    return any(
        f.stat().st_size > 2048
        for f in Path(folder).iterdir()
        if f.suffix.lower() not in ('.md',) and f.name != 'CREDITS.md'
    )


def download(info, out, s):
    url  = info['url']
    stem = re.sub(r'[^\w\-]', '_', Path(url).stem)[:80]
    ext  = Path(url).suffix or '.jpg'
    dest = out / (stem + ext)
    if dest.exists() and dest.stat().st_size > 2048:
        print(f"  skip {dest.name}")
        return True
    print(f"  -> {info['w']}x{info['h']}  {url[-60:]}")
    r = _host_get(url, s, timeout=60, stream=True)
    size = 0
    with open(dest, 'wb') as f:
        for chunk in r.iter_content(65536):
            f.write(chunk); size += len(chunk)
    print(f"    {dest.name} ({size:,} bytes)")
    return True


def write_credits(folder, items, source_desc):
    lines = [f"Source: Wikimedia Commons — {source_desc}", ""]
    for info in items:
        lines += [
            f"## {info['title']}",
            f"URL: {info['url']}",
            f"Dimensions: {info['w']}x{info['h']}",
            f"License: {info['license']}",
            f"Author: {info['author']}",
            "",
        ]
    (Path(folder) / 'CREDITS.md').write_text('\n'.join(lines), encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source', nargs='?', help='Category:Name or File:Name.jpg')
    ap.add_argument('folder')
    ap.add_argument('--search', metavar='QUERY')
    ap.add_argument('--max', type=int, default=50)
    ap.add_argument('--min-px', type=int, default=0)
    ap.add_argument('--delay', type=float, default=1.5)
    args = ap.parse_args()

    source = args.search or args.source
    if not source:
        ap.print_help(); sys.exit(1)

    if not acquire_lock():
        print(f"another commons-grab.py run appears active ({LOCK_FILE}) -- "
              f"concurrent pulls trigger Wikimedia 429s regardless of UA. "
              f"wait for it to finish, or delete the lock file if it's stale.")
        sys.exit(1)

    try:
        _run(args, source)
    finally:
        release_lock()


def _run(args, source):
    s = make_session()

    out = Path(args.folder)
    out.mkdir(parents=True, exist_ok=True)

    if args.search or (source and not source.startswith(('Category:', 'File:'))):
        print(f"search: {source!r}")
        titles = list(search_files(source, s, limit=args.max))
        mode = f"search:{source}"
    elif source.startswith('File:'):
        titles = [source]
        mode = source
    else:
        print(f"category: {source}")
        titles = list(category_files(source, s, limit=args.max))
        mode = source

    print(f"{len(titles)} files found")
    if not titles: sys.exit(0)

    # batch imageinfo 20 at a time
    all_info = []
    for i in range(0, len(titles), 20):
        all_info.extend(file_info(titles[i:i+20], s))
        time.sleep(0.4)

    if args.min_px:
        all_info = [f for f in all_info if f['px'] >= args.min_px]

    # largest images first
    all_info.sort(key=lambda f: f['px'], reverse=True)
    print(f"downloading {len(all_info)} (sorted by size desc)")

    done = []
    for i, info in enumerate(all_info):
        try:
            download(info, out, s)
            done.append(info)
        except Exception as e:
            print(f"  FAIL {info['title']}: {e}")
        if i < len(all_info) - 1:
            time.sleep(args.delay)

    if done:
        write_credits(out, done, mode)
    print(f"\ndone: {len(done)}/{len(all_info)}")

if __name__ == '__main__':
    main()
