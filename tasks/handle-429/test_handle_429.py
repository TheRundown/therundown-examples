"""Offline test: a local stub server returns 429s; no real API is contacted.

Run: python3 -m unittest -v test_handle_429   (from this folder)
"""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import handle_429


def serve(script):
    """Start a stub that answers requests from `script`: a list of (status, headers, body)."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.headers.get("X-TheRundown-Key"))
            status, headers, body = script[min(len(seen), len(script)) - 1]
            payload = json.dumps(body).encode()
            self.send_response(status)
            for name, value in headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/x", seen


BURST = (429, {"Retry-After": "2"}, {"error": "Rate limit exceeded", "limit": 1})
OK = (200, {}, {"events": [{}]})


class Handle429Test(unittest.TestCase):
    def run_case(self, script, **kwargs):
        server, url, seen = serve(script)
        waits = []
        try:
            result = handle_429.get_json(url, "k", sleep=waits.append, log=lambda *_: None, **kwargs)
        except handle_429.GaveUp as reason:
            result = reason
        finally:
            server.shutdown()
            server.server_close()
        return result, waits, seen

    def test_honours_retry_after_then_succeeds(self):
        result, waits, seen = self.run_case([BURST, BURST, OK])
        self.assertEqual(result, {"events": [{}]})
        self.assertEqual(len(seen), 3)
        self.assertEqual(len(waits), 2)
        self.assertTrue(all(2.0 <= w <= 2.25 for w in waits), waits)

    def test_backoff_without_retry_after_is_bounded_and_gives_up(self):
        no_header = (429, {}, {"error": "Rate limit exceeded"})
        result, waits, seen = self.run_case([no_header], max_attempts=4, max_wait=3)
        self.assertIsInstance(result, handle_429.GaveUp)
        self.assertEqual(len(seen), 4)  # bounded attempts, no endless loop
        self.assertTrue(all(0 < w <= 3 for w in waits), waits)

    def test_daily_cap_is_not_retried(self):
        cap = (429, {"Retry-After": "40000"}, {"error": "Daily data point limit reached"})
        result, waits, seen = self.run_case([cap])
        self.assertIsInstance(result, handle_429.GaveUp)
        self.assertEqual((len(seen), waits), (1, []))

    def test_long_retry_after_exceeds_budget(self):
        slow = (429, {"Retry-After": "600"}, {"error": "Rate limit exceeded"})
        result, waits, seen = self.run_case([slow], max_wait=30)
        self.assertIsInstance(result, handle_429.GaveUp)
        self.assertEqual(waits, [])

    def test_other_errors_are_not_retried(self):
        import urllib.error
        server, url, seen = serve([(401, {}, {"error": "bad key"})])
        try:
            with self.assertRaises(urllib.error.HTTPError):
                handle_429.get_json(url, "k", sleep=lambda s: None, log=lambda *_: None)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(len(seen), 1)


if __name__ == "__main__":
    unittest.main()
