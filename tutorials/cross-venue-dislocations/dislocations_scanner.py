"""Scan cross-venue price dislocations between sharp sportsbook consensus and prediction exchanges.

Usage:
    export RUNDOWN_KEY='<your API key>'
    python dislocations_scanner.py --sample                     # 0 data points, works on any key (incl. Free)
    python dislocations_scanner.py --sport 4                    # live NBA dislocations today (Ultra+)
    python dislocations_scanner.py --sport 4 --venue exchange --min-edge-bps 150 --sort ev

Calls:
    - GET /api/v2/odds/sample (0 data points, fixed showcase with consensus + dislocations)
    - GET /api/v2/sports/{sport_id}/odds/dislocations/{date} (Ultra+ live ranked dislocations)
"""

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone

import requests

API = "https://therundown.io/api/v2"
MARKET_NAMES = {1: "Moneyline", 2: "Spread", 3: "Total"}
OFFSET = 300  # minutes behind UTC: US Eastern standard time


def fetch_json(path, key, params=None):
    resp = requests.get(
        API + path,
        params=params,
        headers={"X-TheRundown-Key": key},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json(), resp.headers


def format_dislocation_row(row):
    venue = row.get("affiliate_name") or f"book-{row.get('affiliate_id', '?')}"
    vtype = row.get("venue_type") or "?"
    market = MARKET_NAMES.get(row.get("market_id"), f"m{row.get('market_id', '?')}")
    line = f" {row['line']}" if row.get("line") else ""
    posted = row.get("posted_price") or "?"
    fair_prob = row.get("fair_probability")
    fair_pct = f"{fair_prob * 100:.1f}%" if isinstance(fair_prob, (int, float)) else "?"
    bps = row.get("dislocation_bps")
    bps_str = f"+{bps} bps" if isinstance(bps, (int, float)) else "?"
    ev = row.get("ev_pct")
    ev_str = f"+{ev:.2f}% EV" if isinstance(ev, (int, float)) else "?"
    liq = row.get("liquidity_usd")
    liq_str = f"  liq=${liq:,.0f}" if isinstance(liq, (int, float)) and liq > 0 else ""
    return (
        f"{venue:<16} ({vtype:<10})  {market}{line:<8}  "
        f"price={posted:<6}  fair={fair_pct:<6}  {bps_str:<9}  {ev_str}{liq_str}"
    )


def run_scanner(args, key):
    if args.sample:
        data, headers = fetch_json("/odds/sample", key)
        rows = data.get("dislocations") or []
        print(
            f"Sample showcase (X-Datapoints: {headers.get('X-Datapoints', '0')}) - "
            f"{len(rows)} sample dislocation(s)"
        )
    else:
        params = {
            "offset": OFFSET,
            "venue_type": args.venue,
            "min_edge_bps": args.min_edge_bps,
            "sort": args.sort,
            "limit": args.limit,
        }
        if args.min_liquidity_usd is not None:
            params["min_liquidity_usd"] = args.min_liquidity_usd
        data, headers = fetch_json(
            f"/sports/{args.sport}/odds/dislocations/{args.date}",
            key,
            params=params,
        )
        rows = data.get("dislocations") or []
        meta = data.get("meta") or {}
        print(
            f"Sport {args.sport} ({args.date})  count={meta.get('count', len(rows))}  "
            f"source={meta.get('source', '?')}  X-Datapoints={headers.get('X-Datapoints', '?')}"
        )

    if not rows:
        print("No positive-edge dislocations matched your filters.")
        return 0

    for row in rows[: args.limit]:
        print("  " + format_dislocation_row(row))
    return len(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--sample",
        action="store_true",
        help="Read zero-datapoint /api/v2/odds/sample showcase (works on Free+ keys)",
    )
    ap.add_argument("--sport", type=int, default=4, help="Sport ID (default: 4 = NBA)")
    ap.add_argument(
        "--date",
        default=(datetime.now(timezone.utc) - timedelta(minutes=OFFSET)).date().isoformat(),
        help="US Eastern date YYYY-MM-DD (default: today)",
    )
    ap.add_argument(
        "--venue",
        choices=("exchange", "sportsbook", "all"),
        default="exchange",
        help="Filter venue_type (default: exchange)",
    )
    ap.add_argument("--min-edge-bps", type=int, default=100, help="Minimum edge in basis points")
    ap.add_argument("--min-liquidity-usd", type=float, default=None, help="Minimum top-of-book liquidity USD")
    ap.add_argument("--sort", choices=("edge", "ev", "profit"), default="edge")
    ap.add_argument("--limit", type=int, default=15)
    args = ap.parse_args()

    key = os.environ.get("RUNDOWN_KEY")
    if not key:
        sys.exit("Set RUNDOWN_KEY first; see https://docs.therundown.io/quickstart")

    run_scanner(args, key)


if __name__ == "__main__":
    main()
