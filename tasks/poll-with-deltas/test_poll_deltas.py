"""Offline tests for the delta path against a local stub server (no real API).

Run: python3 -m unittest -v test_poll_deltas   (from this folder)
"""
import json
import threading
import unittest
import unittest.mock
from http.server import BaseHTTPRequestHandler, HTTPServer

import poll_deltas as pd


def serve(routes):
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            status, headers, body = routes(self.path, len(seen))
            payload = json.dumps(body).encode()
            self.send_response(status)
            for k, v in headers.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, seen


EVENT = {"event_id": "e1", "markets": [{"market_id": 1, "participants": [
    {"id": 7, "type": "TYPE_TEAM", "lines": [{"prices": {"19": {"price": -110}}}]}]}]}


def row(price, closed_at=""):
    return {"event_id": "e1", "market_id": 1, "participant_id": 7, "participant_type": "TYPE_TEAM",
            "line": "", "affiliate_id": 19, "price": price, "closed_at": closed_at}


class PollDeltasTest(unittest.TestCase):
    def test_cursor_validation(self):
        self.assertEqual(pd.positive_cursor("123"), 123)
        self.assertEqual(pd.positive_cursor(5), 5)
        for bad in (0, "0", "", None, True, "abc", -1, "1.5"):
            self.assertIsNone(pd.positive_cursor(bad), bad)

    def test_apply_deltas_updates_closes_and_ignores_other_events(self):
        k = pd.key_of("e1", 1, 7, "TYPE_TEAM", "", 19)
        prices = {k: -110.0}
        self.assertEqual(pd.apply_deltas([row("-120.0000")], {"e1"}, prices), 1)
        self.assertEqual(prices[k], -120.0)
        other = dict(row("-130"), event_id="zzz")
        self.assertEqual(pd.apply_deltas([other], {"e1"}, prices), 0)
        self.assertEqual(pd.apply_deltas([row("-120", "2026-12-06T00:00:00Z")], {"e1"}, prices), 1)
        self.assertEqual(prices, {k: None})
        self.assertEqual(pd.apply_deltas([row("-105")], {"e1"}, prices), 0)  # from before the close: still closed
        self.assertEqual(pd.open_count(prices), 0)
        self.assertEqual(pd.apply_deltas([dict(row("-105"), change_type="reopen")], {"e1"}, prices), 1)
        self.assertEqual(prices[k], -105.0)

    def test_line_closed_in_the_snapshot_stays_closed_until_reopen(self):
        event = json.loads(json.dumps(EVENT))
        event["markets"][0]["participants"][0]["lines"][0]["prices"]["19"]["closed_at"] = "2026-12-06T00:00:00Z"
        with unittest.mock.patch.object(pd, "call", return_value=(200, {}, {"events": [event], "meta": {}})):
            prices, events, *_ = pd.snapshot("k")
        self.assertEqual(pd.open_count(prices), 0)
        self.assertEqual(pd.apply_deltas([row("-105")], events, prices), 0)
        self.assertEqual(pd.apply_deltas([dict(row("-105"), change_type="reopen")], events, prices), 1)
        self.assertEqual(pd.open_count(prices), 1)

    def run_main(self, routes, delay, entitled=True):
        import os, sys
        server, seen = serve(routes)
        pd.BASE = f"http://127.0.0.1:{server.server_port}"
        os.environ.update({"RUNDOWN_KEY": "k"})
        os.environ["RUNDOWN_ZERO_DELAY_ENTITLEMENT"] = "1" if entitled else "0"
        sys.argv = ["poll_deltas.py", "--iterations", "2", "--interval", "0"]
        import io, contextlib
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                pd.main()
        finally:
            server.shutdown()
            server.server_close()
        return out.getvalue(), seen

    def routes(self, delay):
        def routes(path, n):
            if "/markets/delta" in path:
                return 200, {}, {"meta": {"delta_last_id": "11" if n == 2 else "12", "has_more": False},
                                 "deltas": [row("-120.0000")]}
            h = {"X-Data-Delay-Seconds": delay} if delay is not None else {}
            return 200, h, {"meta": {"delta_last_id": "10", "affiliate_visibility_token": "tok"},
                            "events": [EVENT]}
        return routes

    def test_delta_mode_uses_integer_cursor_from_snapshot(self):
        out, seen = self.run_main(self.routes("0"), "0")
        self.assertIn("mode: market delta", out)
        deltas = [p for p in seen if "/markets/delta" in p]
        self.assertEqual(len(deltas), 2)
        self.assertIn("last_id=10", deltas[0])
        self.assertIn("affiliate_visibility_token=tok", deltas[0])
        self.assertIn("last_id=11", deltas[1])  # follows the cursor each response returns

    def test_reads_on_while_has_more_even_after_an_empty_response(self):
        pages = {"10": ("11", True, []), "11": ("12", True, []), "12": ("13", False, [row("-120.0000")]),
                 "13": ("13", False, [])}

        def routes(path, n):
            if "/markets/delta" not in path:
                return self.routes("0")(path, n)
            cursor, more, rows = pages[path.split("last_id=")[1].split("&")[0]]
            return 200, {}, {"meta": {"delta_last_id": cursor, "has_more": more}, "deltas": rows}

        out, seen = self.run_main(routes, "0")
        self.assertIn("poll 1: 1 rows, 1 changed, has_more=False", out)
        self.assertEqual(len([p for p in seen if "/markets/delta" in p]), 4)  # three in poll 1, one in poll 2

    def test_page_limit_keeps_the_cursor_for_the_next_poll(self):
        def routes(path, n):
            if "/markets/delta" not in path:
                return self.routes("0")(path, n)
            cursor = int(path.split("last_id=")[1].split("&")[0]) + 1
            return 200, {}, {"meta": {"delta_last_id": str(cursor), "has_more": True}, "deltas": []}

        with unittest.mock.patch.object(pd, "MAX_PAGES", 3):
            out, seen = self.run_main(routes, "0")
        cursors = [int(p.split("last_id=")[1].split("&")[0]) for p in seen if "/markets/delta" in p]
        self.assertEqual(cursors, [10, 11, 12, 13, 14, 15])
        self.assertIn("has_more=True", out)

    def test_no_delta_when_delay_unknown_or_not_entitled(self):
        for delay, entitled in ((None, True), ("300", True), ("0", False)):
            out, seen = self.run_main(self.routes(delay), delay, entitled)
            self.assertIn("repeated narrow snapshots", out)
            self.assertFalse([p for p in seen if "/markets/delta" in p])


if __name__ == "__main__":
    unittest.main()
