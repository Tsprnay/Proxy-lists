import argparse
import datetime
import hashlib
import hmac
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

FILES = ('all.txt', 'all_no_ports.txt', 'http.txt', 'https.txt', 'socks4.txt', 'socks5.txt')
MIN_RATIO = 0.5
ATTEMPTS = 3
CONTENT_TYPE = 'text/plain; charset=utf-8'
CACHE_CONTROL = 'public, max-age=300, s-maxage=600'


class UploadError(Exception):
    pass


def sign(method, url, headers, body, key_id, secret, now=None, region='auto'):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    stamp = now.strftime('%Y%m%dT%H%M%SZ')
    scope = f'{stamp[:8]}/{region}/s3/aws4_request'
    parts = urllib.parse.urlsplit(url)
    digest = hashlib.sha256(body).hexdigest()
    headers = {**headers, 'host': parts.netloc, 'x-amz-date': stamp, 'x-amz-content-sha256': digest}
    names = sorted(headers)
    signed = ';'.join(names)
    canonical = '\n'.join([
        method, parts.path, parts.query,
        *(f'{name}:{headers[name]}' for name in names), '', signed, digest,
    ])
    to_sign = '\n'.join(['AWS4-HMAC-SHA256', stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    key = f'AWS4{secret}'.encode()
    for part in (*scope.split('/'), to_sign):
        key = hmac.new(key, part.encode(), hashlib.sha256).digest()
    headers['authorization'] = (
        f'AWS4-HMAC-SHA256 Credential={key_id}/{scope}, SignedHeaders={signed}, Signature={key.hex()}'
    )
    return headers


class Bucket:
    def __init__(self, endpoint, bucket, key_id, secret):
        self.base = f'{endpoint.rstrip("/")}/{urllib.parse.quote(bucket, safe="")}'
        self.key_id = key_id
        self.secret = secret

    def request(self, method, name, headers=None, body=b''):
        url = f'{self.base}/{urllib.parse.quote(name)}'
        for attempt in range(ATTEMPTS):
            if attempt:
                time.sleep(2 ** attempt)
            signed = sign(method, url, headers or {}, body, self.key_id, self.secret)
            request = urllib.request.Request(url, data=body or None, headers=signed, method=method)
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    return response.status, response.headers
            except urllib.error.HTTPError as e:
                if e.code == 404 and method == 'HEAD':
                    return 404, e.headers
                error = f'HTTP {e.code}'
                if e.code < 500 and e.code != 429:
                    break
            except OSError as e:
                error = type(e).__name__
        raise UploadError(f'{method} {name}: {error}')

    def head(self, name):
        status, headers = self.request('HEAD', name)
        if status == 404:
            return None
        count = headers.get('x-amz-meta-count', '')
        return {'etag': headers.get('ETag', '').strip('"'), 'count': int(count) if count.isdigit() else None}

    def put(self, name, body, count):
        self.request('PUT', name, {
            'content-type': CONTENT_TYPE,
            'cache-control': CACHE_CONTROL,
            'x-amz-meta-count': str(count),
        }, body)


def decide(body, remote, allow_shrink=False):
    count = body.count(b'\n')
    if not count:
        return 'reject', 'list is empty'
    if remote is None:
        return 'upload', f'{count} lines, new file'
    if remote['etag'] == hashlib.md5(body).hexdigest():
        return 'skip', f'{count} lines, unchanged'
    before = remote['count']
    if before and count < before * MIN_RATIO and not allow_shrink:
        return 'reject', f'shrank from {before} to {count} lines'
    return 'upload', f'{count} lines, was {before if before is not None else "unknown"}'


def run(bucket, folder, dry_run=False, allow_shrink=False):
    failed = False
    for name in FILES:
        path = folder / name
        try:
            body = path.read_bytes() if path.exists() else b''
            remote = bucket.head(name) if bucket else None
            action, reason = decide(body, remote, allow_shrink)
            if action == 'upload' and not dry_run:
                bucket.put(name, body, body.count(b'\n'))
        except UploadError as e:
            action, reason = 'error', str(e)
        failed |= action in ('reject', 'error')
        print(f'{"[dry-run] " if dry_run else ""}{action:6} {name}: {reason}')
    return not failed


def bucket_from_env():
    names = ('R2_ACCOUNT_ID', 'R2_BUCKET', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY')
    values = [os.environ.get(name, '').strip() for name in names]
    missing = [name for name, value in zip(names, values) if not value]
    if missing:
        return None, missing
    account, bucket, key_id, secret = values
    return Bucket(f'https://{account}.r2.cloudflarestorage.com', bucket, key_id, secret), []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dir', type=Path, default=Path('dist'))
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--allow-shrink', action='store_true')
    args = parser.parse_args()
    bucket, missing = bucket_from_env()
    if missing:
        if not args.dry_run:
            sys.exit(f'Not set: {", ".join(missing)}')
        print(f'Not set: {", ".join(missing)}. Comparing with an empty bucket.')
    if not run(bucket, args.dir, args.dry_run, args.allow_shrink):
        sys.exit(1)


if __name__ == '__main__':
    main()
