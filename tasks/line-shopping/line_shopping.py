"""For one event, find the best price per side across the books in the response.

Run: RUNDOWN_KEY=<your key> python3 line_shopping.py [event_id]
Without an event_id it picks the first event today that has open moneyline prices.
Standard library only. American odds: a higher number is a better price for the bettor
(+350 beats +341, and -438 beats -450).
"""
import json
import math
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://therundown.io/api/v2"
BOOKS = {"19": "DraftKings", "22": "BetMGM", "23": "FanDuel"}
OFFSET = 300  # minutes behind UTC: US Eastern standard time
PARAMS = "market_ids=1&affiliate_ids=19,22,23&main_line=true"


def get(path, key):
    request = urllib.request.Request(BASE + path, headers={"X-TheRundown-Key": key})
    with urllib.request.urlopen(request, timeout=15) as response:
        print(f"HTTP {response.status}  X-Data-Delay-Seconds: "
              f"{response.headers.get('X-Data-Delay-Seconds', '(not sent)')}")
        return json.load(response)


def open_price(quote):
    """Return a usable price, or None. V2 marks a closed price with a non-empty closed_at."""
    if quote.get("closed_at"):
        return None
    price = quote.get("price")
    if price is None or isinstance(price, bool):
        return None
    price = float(price)
    return price if math.isfinite(price) and price not in (0, 0.0001) else None


def best_prices(event):
    """Return {(market_id, side, line): (best_price, [book ids at that price], all {book: price})}."""
    best = {}
    for market in event.get("markets", []):
        for participant in market.get("participants", []):
            for line in participant.get("lines", []):
                quotes = {b: p for b, q in line.get("prices", {}).items()
                          if (p := open_price(q)) is not None}
                if not quotes:
                    continue
                top = max(quotes.values())
                best[(market["market_id"], participant["name"], line.get("value", ""))] = (
                    top, [b for b, p in quotes.items() if p == top], quotes)
    return best


def main():
    key = os.environ.get("RUNDOWN_KEY")
    if not key:
        sys.exit("Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart")
    if len(sys.argv) > 1:
        events = get(f"/events/{sys.argv[1]}?{PARAMS}&hide_closed=true", key).get("events", [])
    else:
        today = (datetime.now(timezone.utc) - timedelta(minutes=OFFSET)).date().isoformat()
        events = get(f"/sports/4/events/{today}?offset={OFFSET}&{PARAMS}&hide_closed=true", key).get("events", [])
    for event in events:
        best = best_prices(event)
        if not best:
            continue
        away, home = (t["name"] for t in event["teams"][:2])
        print(f"{away} @ {home}  ({event['event_id']})")
        for (market_id, side, value), (top, books, quotes) in best.items():
            names = " / ".join(BOOKS.get(b, b) for b in books)
            others = ", ".join(f"{BOOKS.get(b, b)} {p:+g}" for b, p in sorted(quotes.items()))
            print(f"  market {market_id}  {side:<20} best {top:+g} at {names}   [{others}]")
        return
    print("No event with open prices found; try another sport or date.")


if __name__ == "__main__":
    main()
