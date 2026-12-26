import asyncio
import tempfile
import unittest
from pathlib import Path

from aiohttp import web

import main


class ParseTest(unittest.TestCase):
    def test_formats(self):
        text = 'socks5://9.9.9.9:1080\r\n8.8.8.1:80:US\n 4.4.4.4:8080 extra\n9.9.9.9:01080'
        self.assertEqual(main.parse(text), {'9.9.9.9:1080', '8.8.8.1:80', '4.4.4.4:8080'})

    def test_rejects_bad_values(self):
        bad = ['9.9.9.9:0', '9.9.9.9:65536', '9.9.9.9:123456', '303.303.303.303:80', '1.2.3.4.5:80',
               '10.0.0.1:80', '127.0.0.1:80', '192.168.1.1:80', '100.64.0.1:80', '224.0.0.1:80',
               '0.0.0.0:80', '255.255.255.255:80', '1.1.1.1:80', 'user:pass@9.9.9.9:80', 'text']
        for line in bad:
            self.assertEqual(main.parse(line), set(), line)

    def test_rejects_html(self):
        self.assertEqual(main.parse('\n<html>9.9.9.9:80</html>'), set())


class ListsTest(unittest.TestCase):
    def test_port_spam(self):
        ok = {f'9.9.9.9:{p}' for p in range(1, 21)}
        spam = {f'9.9.9.8:{p}' for p in range(1, 22)}
        self.assertEqual(main.drop_port_spam(ok | spam), ok)

    def test_order_is_shuffled_and_stable(self):
        items = [f'9.9.9.{i}:80' for i in range(200)]
        result = main.stable_shuffle(items)
        self.assertEqual(result, main.stable_shuffle(reversed(items)))
        self.assertNotEqual(result, sorted(items))
        self.assertEqual(sorted(result), sorted(items))

    def test_all_is_union(self):
        found = {'http': {'9.9.9.9:80'}, 'https': {'9.9.9.9:80'}, 'socks4': {'9.9.9.9:81'}, 'socks5': set()}
        lists = main.build_lists(found)
        self.assertEqual(lists['all'], {'9.9.9.9:80', '9.9.9.9:81'})
        self.assertEqual(lists['all_no_ports'], {'9.9.9.9'})
        with tempfile.TemporaryDirectory() as tmp:
            main.write_lists(lists, Path(tmp))
            self.assertEqual((Path(tmp) / 'http.txt').read_bytes(), b'9.9.9.9:80\n')
            self.assertEqual(len(list(Path(tmp).iterdir())), 6)


class FetchTest(unittest.TestCase):
    def test_retries_and_errors(self):
        calls = {'flaky': 0, 'missing': 0}

        async def flaky(request):
            calls['flaky'] += 1
            return web.Response(status=503) if calls['flaky'] == 1 else web.Response(text='9.9.9.9:80')

        async def missing(request):
            calls['missing'] += 1
            return web.Response(status=404)

        async def scenario():
            app = web.Application()
            app.add_routes([web.get('/flaky', flaky), web.get('/missing', missing)])
            runner = web.AppRunner(app)
            await runner.setup()
            site = web.TCPSite(runner, '127.0.0.1', 0)
            await site.start()
            base = f'http://127.0.0.1:{runner.addresses[0][1]}'
            sites = {'http': [base + '/flaky'], 'https': [base + '/missing'], 'socks4': [], 'socks5': []}
            try:
                return base, await main.collect(sites)
            finally:
                await runner.cleanup()

        base, result = asyncio.run(scenario())
        self.assertEqual(result[base + '/flaky'], '9.9.9.9:80')
        self.assertIsInstance(result[base + '/missing'], main.SourceError)
        self.assertEqual(calls, {'flaky': 2, 'missing': 1})


if __name__ == '__main__':
    unittest.main()
