#!/usr/bin/env python3
"""openverse-grab.py — search Openverse (Flickr, Met, Smithsonian, Rijksmuseum, etc.)

Openverse aggregates openly-licensed images from 300+ institutions.
Anonymous: 100 req/hr. Authenticated: 10,000 req/hr.

Register once:
    curl -X POST https://api.openverse.org/v1/auth_tokens/register/ \
         -H "Content-Type: application/json" \
         -d '{"name":"myapp","description":"research","email":"you@example.com"}'
Then set env vars OPENVERSE_CLIENT_ID and OPENVERSE_CLIENT_SECRET.

    openverse-grab.py "pneumatic tube post office diagram" <folder>
    openverse-grab.py "coal mine survey map" <folder> --max 40
    openverse-grab.py "underground railway construction" <folder> --source flickr
    openverse-grab.py "cave map" <folder> --license cc0,pdm --source smithsonian,met
"""
import argparse, os, re, sys, time
from pathlib import Path
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import backoff

API      = "https://api.openverse.org/v1/images/"
AUTH_URL = "https://api.openverse.org/v1/auth_tokens/token/"
# Openverse is an API with its own auth — a real static identifying UA,
# not a rotated browser impersonation. see scripts/user_agents.py.
UA       = "scraping-101/1.0 (https://github.com/hed0rah/scraping-101; openverse) python-requests"

# useful sources: flickr, met, smithsonian, rijksmuseum, clevelandmuseum,
# brooklynmuseum, europeana, nasa, digitalcommonwealth, nypl, loc


def get_token(client_id, client_secret):
    """exchange client credentials for a bearer token (expires in 12h)."""
    r = requests.post(AUTH_URL, data={
        'grant_type': 'client_credentials',
        'client_id': client_id,
        'client_secret': client_secret,
    }, timeout=10)
    r.raise_for_status()
    return r.json()['access_token']


def make_session():
    s = requests.Session()
    retry = Retry(total=3, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
    s.mount('https://', HTTPAdapter(max_retries=retry))
    s.mount('http://', HTTPAdapter(max_retries=retry))
    s.headers['User-Agent'] = UA
    client_id     = os.environ.get('OPENVERSE_CLIENT_ID')
    client_secret = os.environ.get('OPENVERSE_CLIENT_SECRET')
    if client_id and client_secret:
        try:
            token = get_token(client_id, client_secret)
            s.headers['Authorization'] = f'Bearer {token}'
            print("openverse: authenticated (10k req/hr)")
        except Exception as e:
            print(f"openverse: auth failed ({e}), falling back to anonymous (100 req/hr)")
    else:
        print("openverse: anonymous (100 req/hr) — set OPENVERSE_CLIENT_ID/SECRET to unlock 10k")
    return s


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


def search(query, license_=None, source=None, page_size=20, page=1, s=None):
    params = {'q': query, 'page_size': page_size, 'page': page}
    if license_: params['license'] = license_
    if source:   params['source']  = source
    return _host_get(API, s, params=params).json()


def best_url(result):
    # Openverse 'url' is the actual image file; thumbnail is low-res fallback
    return result.get('url') or result.get('thumbnail')


def attribution(result):
    return (
        f"Title:   {result.get('title') or 'Untitled'}\n"
        f"Creator: {result.get('creator') or 'unknown'}\n"
        f"Source:  {result.get('source') or ''}\n"
        f"License: {result.get('license') or 'unknown'} — {result.get('license_url') or ''}\n"
        f"URL:     {result.get('foreign_landing_url') or result.get('url') or ''}\n"
    )


def download_one(result, out, s, idx):
    url = best_url(result)
    if not url:
        print(f"  [{idx}] no URL — skip")
        return False

    ext  = Path(url.split('?')[0]).suffix.lower()
    if ext not in ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.gif', '.webp', '.pdf'):
        ext = '.jpg'
    slug = re.sub(r'[^\w\-]', '_', result.get('title') or f'image_{idx}')[:60]
    dest = out / f"{idx:03d}_{slug}{ext}"

    if dest.exists() and dest.stat().st_size > 2048:
        print(f"  [{idx}] skip {dest.name}")
        return True

    print(f"  [{idx}] {url[:75]}")
    try:
        r = _host_get(url, s, timeout=45, stream=True)
        size = 0
        with open(dest, 'wb') as f:
            for chunk in r.iter_content(65536):
                f.write(chunk); size += len(chunk)
        print(f"       -> {dest.name} ({size:,} bytes)")
        return True
    except Exception as e:
        print(f"       FAIL: {e}")
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('query')
    ap.add_argument('folder')
    ap.add_argument('--max', type=int, default=20)
    ap.add_argument('--license', help='e.g. cc0,pdm,by,by-sa  (comma-separated)')
    ap.add_argument('--source', help='e.g. flickr,met,smithsonian  (comma-separated)')
    ap.add_argument('--delay', type=float, default=1.2)
    args = ap.parse_args()

    s = make_session()

    out = Path(args.folder)
    out.mkdir(parents=True, exist_ok=True)

    print(f"openverse: {args.query!r}  source={args.source or 'all'}  license={args.license or 'any'}")

    results, page = [], 1
    while len(results) < args.max:
        need = min(20, args.max - len(results))
        try:
            data = search(args.query, args.license, args.source,
                          page_size=need, page=page, s=s)
        except (requests.RequestException, RuntimeError) as e:
            print(f"API error: {e}"); break

        batch = data.get('results', [])
        total = data.get('result_count', 0)
        if not batch: break

        results.extend(batch)
        print(f"  page {page}: +{len(batch)} (pool: {total})")

        if len(results) >= total or len(results) >= args.max:
            break
        page += 1
        time.sleep(0.4)

    print(f"\ndownloading {len(results)} to {args.folder}/")
    credits_parts = [f"Source: Openverse — {args.query!r}\n"]
    ok = 0
    for i, result in enumerate(results, 1):
        if download_one(result, out, s, i):
            ok += 1
            credits_parts.append(attribution(result) + "---")
        if i < len(results):
            time.sleep(args.delay)

    (out / 'CREDITS.md').write_text('\n'.join(credits_parts) + '\n', encoding='utf-8')
    print(f"\ndone: {ok}/{len(results)}")

if __name__ == '__main__':
    main()
