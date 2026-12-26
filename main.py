import argparse
import asyncio
import hashlib
import ipaddress
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import aiohttp

TYPES = ('http', 'https', 'socks4', 'socks5')
MAX_PORTS_PER_IP = 20
MAX_BODY = 20 * 1024 * 1024
ATTEMPTS = 3
RETRY_STATUSES = {408, 429, 500, 502, 503, 504}
PUBLIC_RESOLVERS = {'1.1.1.1', '8.8.8.8', '8.8.4.4'}
PROXY_RE = re.compile(r'(?<![\d.@])((?:\d{1,3}\.){3}\d{1,3}):(\d{1,5})(?!\d)')


class SourceError(Exception):
    pass


def is_public_ip(ip):
    try:
        address = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    return address.is_global and not address.is_multicast and ip not in PUBLIC_RESOLVERS


def parse(text):
    if text.lstrip()[:1] == '<':
        return set()
    valid = {}
    proxies = set()
    for ip, port in PROXY_RE.findall(text):
        port = int(port)
        if not 1 <= port <= 65535:
            continue
        if ip not in valid:
            valid[ip] = is_public_ip(ip)
        if valid[ip]:
            proxies.add(f'{ip}:{port}')
    return proxies


def drop_port_spam(proxies, limit=MAX_PORTS_PER_IP):
    by_ip = defaultdict(list)
    for proxy in proxies:
        by_ip[proxy.split(':')[0]].append(proxy)
    return {p for group in by_ip.values() if len(group) <= limit for p in group}


def stable_shuffle(items):
    # Order depends only on the content, so an unchanged list keeps its hash.
    return sorted(items, key=lambda item: hashlib.blake2b(item.encode(), digest_size=8).digest())


def build_lists(found):
    lists = {name: drop_port_spam(found[name]) for name in TYPES}
    lists['all'] = set().union(*lists.values())
    lists['all_no_ports'] = {proxy.split(':')[0] for proxy in lists['all']}
    return lists


def write_lists(lists, out):
    out.mkdir(parents=True, exist_ok=True)
    for name, items in lists.items():
        body = ''.join(f'{item}\n' for item in stable_shuffle(items))
        (out / f'{name}.txt').write_bytes(body.encode())


async def fetch(session, url):
    error = None
    for attempt in range(ATTEMPTS):
        if attempt:
            await asyncio.sleep(2 ** attempt)
        try:
            async with session.get(url) as response:
                if response.status != 200:
                    error = f'HTTP {response.status}'
                    if response.status in RETRY_STATUSES:
                        continue
                    break
                body = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    body += chunk
                    if len(body) > MAX_BODY:
                        raise SourceError('response is too large')
                return body.decode('utf-8', 'replace')
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            error = str(e) or type(e).__name__
    raise SourceError(error)


async def collect(sites):
    urls = list(dict.fromkeys(url for name in TYPES for url in sites[name]))
    connector = aiohttp.TCPConnector(limit=16, limit_per_host=8)
    timeout = aiohttp.ClientTimeout(total=30, connect=10)
    headers = {'User-Agent': 'Mozilla/5.0'}
    async with aiohttp.ClientSession(connector=connector, timeout=timeout, headers=headers) as session:
        results = await asyncio.gather(*(fetch(session, url) for url in urls), return_exceptions=True)
    for result in results:
        if isinstance(result, BaseException) and not isinstance(result, SourceError):
            raise result
    return dict(zip(urls, results))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sites', type=Path, default=Path('sites.json'))
    parser.add_argument('--out', type=Path, default=Path('dist'))
    args = parser.parse_args()
    sites = json.loads(args.sites.read_text(encoding='utf-8'))

    started = time.perf_counter()
    responses = asyncio.run(collect(sites))
    downloaded = time.perf_counter()

    found = {}
    for name in TYPES:
        found[name] = set()
        for url in sites[name]:
            response = responses[url]
            if isinstance(response, SourceError):
                print(f'FAIL {name:6} {url}: {response}')
                continue
            proxies = parse(response)
            print(f'{"ok  " if proxies else "EMPTY"} {name:6} {len(proxies):6} {url}')
            found[name] |= proxies

    lists = build_lists(found)
    write_lists(lists, args.out)
    finished = time.perf_counter()
    print(', '.join(f'{name}: {len(items)}' for name, items in lists.items()))
    print(f'download {downloaded - started:.2f}s, parse {finished - downloaded:.2f}s')

    empty = [name for name, items in lists.items() if not items]
    if empty:
        sys.exit(f'No proxies found for: {", ".join(empty)}')


if __name__ == '__main__':
    main()
