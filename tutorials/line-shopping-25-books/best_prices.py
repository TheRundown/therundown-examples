"""Line shopping for one event: every book's price per side, best price marked.

Usage:
    export RUNDOWN_KEY='<your API key>'
    python best_prices.py                      # picks the first open event for --sport/--date
    python best_prices.py --event-id <event_id>

Prices are American odds, so the higher number is the better payout for the
bettor (+150 beats +120, and -105 beats -110). Books are only compared when
they quote the same line value.
"""
import argparse
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import requests

API = "https://therundown.io/api/v2"
OFFSET = 300  # minutes behind UTC: US Eastern standard time
KINDS = {1: "Moneyline", 2: "Spread", 3: "Total"}


def get(path, key, params=None):
    resp = requests.get(API + path, params=params, headers={"X-TheRundown-Key": key}, timeout=20)
    resp.raise_for_status()
    return resp


def pick_event(key, sport, date):
    """Cheap lookup: one book, moneyline only, first event that still has an open price."""
    data = get(
        f"/sports/{sport}/events/{date}",
        key,
        {"offset": OFFSET, "market_ids": "1", "affiliate_ids": "19", "main_line": "true", "hide_closed": "true"},
    ).json()
    for event in data.get("events", []):
        if event.get("markets"):
            return event["event_id"]
    sys.exit(f"No open events for sport {sport} on {date}; try --date or --event-id.")


def collect(event):
    """{(market_id, line_value, participant_name): [(book_id, price), ...]} for open prices only."""
    cells = defaultdict(list)
    for market in event.get("markets") or []:
        if market["market_id"] not in KINDS:
            continue
        for part in market.get("participants") or []:
            for line in part.get("lines") or []:
                for book, quote in (line.get("prices") or {}).items():
                    if quote.get("closed_at"):  # V2 closes with closed_at; V1 used 0.0001
                        continue
                    try:
                        price = float(quote["price"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if price == 0.0001:  # defensive: never rank the off-board sentinel
                        continue
                    cells[(market["market_id"], line.get("value", ""), part["name"])].append((book, price))
    return cells


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--event-id")
    ap.add_argument("--sport", type=int, default=4)
    ap.add_argument("--date", default=(datetime.now(timezone.utc) - timedelta(minutes=OFFSET)).date().isoformat(),
                    help="US Eastern date YYYY-MM-DD (default today)")
    ap.add_argument("--top", type=int, default=5, help="books to list per side (0 = all)")
    args = ap.parse_args()
    key = os.environ.get("RUNDOWN_KEY")
    if not key:
        sys.exit("Set RUNDOWN_KEY first; see https://docs.therundown.io/quickstart")

    names = {
        str(a["affiliate_id"]): a["affiliate_name"]
        for a in get("/affiliates", key).json().get("affiliates", [])
    }
    event_id = args.event_id or pick_event(key, args.sport, args.date)
    # No affiliate_ids filter: ask for every book this key can see.
    resp = get(
        f"/events/{event_id}",
        key,
        {"market_ids": "1,2,3", "main_line": "true", "hide_closed": "true"},
    )
    event = resp.json()["events"][0]
    away = [t["name"] for t in event["teams"] if t.get("is_away")]
    home = [t["name"] for t in event["teams"] if not t.get("is_away")]
    teams = " @ ".join(away + home)
    cells = collect(event)
    books_seen = {b for quotes in cells.values() for b, _ in quotes}
    print(f"{teams}   event {event_id}")
    print(f"books quoting this event: {len(books_seen)}   X-Bookmakers: {resp.headers.get('X-Bookmakers', 'not sent')}")

    for market_id, title in KINDS.items():
        keys = sorted(k for k in cells if k[0] == market_id)
        if not keys:
            continue
        print(f"\n{title}")
        for (_, value, side) in keys:
            quotes = [(b, p) for p, b in sorted(((p, b) for b, p in cells[(market_id, value, side)]), reverse=True)]
            if len(quotes) < 2 and market_id != 1:
                continue  # a one-book line has nothing to shop against
            best = quotes[0][1]
            label = f"{side} {value}".strip()
            print(f"  {label}  ({len(quotes)} books)")
            shown = quotes if args.top <= 0 else quotes[: args.top]
            for book, price in shown:
                mark = "  <- best" if price == best else ""
                print(f"    {names.get(book, book):<20} {price:+.0f}{mark}")
            if len(shown) < len(quotes):
                print(f"    ... {len(quotes) - len(shown)} more books (use --top 0 for all)")


if __name__ == "__main__":
    main()
