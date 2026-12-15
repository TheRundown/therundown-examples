"""Offline contract tests for the cross-venue dislocations scanner tutorial."""

import argparse
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tutorials" / "cross-venue-dislocations"))
import dislocations_scanner  # noqa: E402


SAMPLE_PAYLOAD = {
    "sample": True,
    "dislocations": [
        {
            "event_id": "sample-nba-bos-nyk-20261206",
            "sport_id": 4,
            "market_id": 1,
            "line": "",
            "affiliate_id": 24,
            "affiliate_name": "Kalshi",
            "venue_type": "exchange",
            "posted_price": "+118",
            "fair_probability": 0.495,
            "dislocation_bps": 363,
            "ev_pct": 7.91,
            "liquidity_usd": 1250.0,
        }
    ],
}

LIVE_PAYLOAD = {
    "meta": {"source": "redis", "count": 1},
    "dislocations": SAMPLE_PAYLOAD["dislocations"],
}


class DislocationsTutorialTest(unittest.TestCase):
    def test_sample_mode_calls_zero_datapoint_endpoint(self):
        resp = Mock()
        resp.json.return_value = SAMPLE_PAYLOAD
        resp.headers = {"X-Datapoints": "0"}
        args = argparse.Namespace(
            sample=True,
            sport=4,
            date="2026-12-07",
            venue="exchange",
            min_edge_bps=100,
            min_liquidity_usd=None,
            sort="edge",
            limit=15,
        )
        with patch.object(dislocations_scanner.requests, "get", return_value=resp) as get, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            count = dislocations_scanner.run_scanner(args, "test-key")
        self.assertEqual(count, 1)
        self.assertEqual(get.call_args.args[0], "https://therundown.io/api/v2/odds/sample")
        self.assertEqual(get.call_args.kwargs["headers"], {"X-TheRundown-Key": "test-key"})
        self.assertIn("Kalshi", out.getvalue())
        self.assertIn("+363 bps", out.getvalue())
        self.assertIn("$1,250", out.getvalue())

    def test_live_mode_passes_filters_and_formats_output(self):
        resp = Mock()
        resp.json.return_value = LIVE_PAYLOAD
        resp.headers = {"X-Datapoints": "1"}
        args = argparse.Namespace(
            sample=False,
            sport=4,
            date="2026-12-07",
            venue="exchange",
            min_edge_bps=150,
            min_liquidity_usd=500.0,
            sort="ev",
            limit=10,
        )
        with patch.object(dislocations_scanner.requests, "get", return_value=resp) as get, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            count = dislocations_scanner.run_scanner(args, "test-key")
        self.assertEqual(count, 1)
        self.assertEqual(
            get.call_args.args[0],
            "https://therundown.io/api/v2/sports/4/odds/dislocations/2026-12-07",
        )
        self.assertEqual(
            get.call_args.kwargs["params"],
            {
                "offset": 300,
                "venue_type": "exchange",
                "min_edge_bps": 150,
                "min_liquidity_usd": 500.0,
                "sort": "ev",
                "limit": 10,
            },
        )
        self.assertIn("Sport 4 (2026-12-07)", out.getvalue())
        self.assertIn("+7.91% EV", out.getvalue())


if __name__ == "__main__":
    unittest.main()
