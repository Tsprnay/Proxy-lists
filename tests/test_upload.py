import contextlib
import datetime
import hashlib
import io
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import upload


class FakeS3(BaseHTTPRequestHandler):
    def do_HEAD(self):
        item = self.server.objects.get(self.path)
        self.send_response(self.server.head_status or (200 if item else 404))
        if item:
            self.send_header('ETag', f'"{hashlib.md5(item[0]).hexdigest()}"')
            self.send_header('x-amz-meta-count', item[1]['x-amz-meta-count'])
        self.end_headers()

    def do_PUT(self):
        body = self.rfile.read(int(self.headers['Content-Length']))
        self.server.objects[self.path] = body, dict((k.lower(), v) for k, v in self.headers.items())
        self.server.puts.append(self.path)
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


class UploadTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), FakeS3)
        self.server.objects, self.server.puts, self.server.head_status = {}, [], None
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.bucket = upload.Bucket(f'http://127.0.0.1:{self.server.server_port}', 'b', 'id', 'secret')
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name in upload.FILES:
            self.write(name, 100)

    def write(self, name, lines):
        (self.dir / name).write_bytes(b''.join(b'9.9.9.9:%d\n' % (i + 1) for i in range(lines)))

    def run_upload(self, **kwargs):
        self.server.puts.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            return upload.run(self.bucket, self.dir, **kwargs)

    def test_uploads_only_changes(self):
        self.assertTrue(self.run_upload())
        self.assertEqual(len(self.server.puts), 6)
        headers = self.server.objects['/b/http.txt'][1]
        self.assertEqual(headers['content-type'], 'text/plain; charset=utf-8')
        self.assertEqual(headers['cache-control'], 'public, max-age=300, s-maxage=600')
        self.assertTrue(self.run_upload())
        self.assertEqual(self.server.puts, [])
        self.write('http.txt', 90)
        self.assertTrue(self.run_upload())
        self.assertEqual(self.server.puts, ['/b/http.txt'])

    def test_rejects_shrunk_and_empty(self):
        self.run_upload()
        self.write('http.txt', 49)
        self.write('socks4.txt', 0)
        self.write('socks5.txt', 50)
        self.assertFalse(self.run_upload())
        self.assertEqual(self.server.puts, ['/b/socks5.txt'])
        self.assertFalse(self.run_upload(allow_shrink=True))
        self.assertEqual(self.server.puts, ['/b/http.txt'])

    def test_dry_run_and_denied(self):
        self.assertTrue(self.run_upload(dry_run=True))
        self.assertEqual(self.server.puts, [])
        self.server.head_status = 403
        self.assertFalse(self.run_upload())
        self.assertEqual(self.server.puts, [])

    def test_signature(self):
        # GET Object example from the AWS Signature Version 4 documentation.
        now = datetime.datetime(2013, 5, 24, tzinfo=datetime.timezone.utc)
        headers = upload.sign('GET', 'https://examplebucket.s3.amazonaws.com/test.txt', {'range': 'bytes=0-9'}, b'',
                              'AKIAIOSFODNN7EXAMPLE', 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY', now, 'us-east-1')
        self.assertTrue(headers['authorization'].endswith(
            'f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41'))


if __name__ == '__main__':
    unittest.main()
