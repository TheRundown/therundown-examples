"""Opener versus closer, and a short price history, for one market on one finished event.

Run: RUNDOWN_KEY=<your key> python3 line_movement.py [event_id]
Without an event_id it picks the first finished NBA game from yesterday.
Uses GET /events/{id}/openers, /events/{id}/closing and /events/{id}/markets/{market_id}/history.
Standard library only. Plan access: see the README.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://therundown.io/api/v2"
BOOKS = {"19": "DraftKings", "22": "BetMGM", "23": "FanDuel"}
FILTER = "market_ids=1&affiliate_ids=19,22,23"  # full-game moneyline, three books
HISTORY_POINTS = 8
OFFSET = 300  # minutes behind UTC: US Eastern standard time


def get(path, key):
    request = urllib.request.Request(BASE + path, headers={"X-TheRundown-Key": key})
    with urllib.request.urlopen(request, timeout=15) as response:
        print(f"GET {path.split('?')[0]}  HTTP {response.status}  "
              f"X-Data-Delay-Seconds: {response.headers.get('X-Data-Delay-Seconds', '(not sent)')}")
        return json.load(response)


def side_prices(snapshot):
    """{(participant_id, name): {book: price}} from a V2 openers/closing response."""
    out = {}
    for event in snapshot.get("events", []):
        for market in event.get("markets", []):
            for participant in market.get("participants", []):
                for line in participant.get("lines", []):
                    for book, quote in line.get("prices", {}).items():
                        if quote.get("price") is not None:
                            out.setdefault((participant["id"], participant["name"]), {})[book] = quote["price"]
    return out


def main():
    key = os.environ.get("RUNDOWN_KEY")
    if not key:
        sys.exit("Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart")
    if len(sys.argv) > 1:
        event_id = sys.argv[1]
    else:
        day = (datetime.now(timezone.utc) - timedelta(days=1, minutes=OFFSET)).date().isoformat()
        listing = get(f"/sports/4/events/{day}?offset={OFFSET}&market_ids=1&affiliate_ids=19", key)
        finals = [e for e in listing.get("events", [])
                  if e.get("score", {}).get("event_status") == "STATUS_FINAL"]
        if not finals:
            sys.exit(f"No finished NBA events on {day}; pass an event_id from a recent date.")
        event_id = finals[0]["event_id"]

    opened = side_prices(get(f"/events/{event_id}/openers?{FILTER}", key))
    closed = side_prices(get(f"/events/{event_id}/closing?{FILTER}", key))
    print(f"\nEvent {event_id}: moneyline opener -> closer")
    for side in opened:
        for book in sorted(opened[side]):
            before, after = opened[side][book], closed.get(side, {}).get(book)
            print(f"  {side[1]:<22} {BOOKS.get(book, book):<11} {before:+g} -> "
                  f"{'n/a' if after is None else f'{after:+g}'}")

    participant_id = next(iter(opened))[0] if opened else None
    if participant_id is None:
        return
    history = get(f"/events/{event_id}/markets/1/history?participant_id={participant_id}"
                  f"&affiliate_ids=19&limit={HISTORY_POINTS}", key)
    print(f"\nFirst {HISTORY_POINTS} recorded points, oldest first (participant {participant_id}, DraftKings)")
    for series in history.get("series", {}).values():
        for point in series["data"]:
            print(f"  {point['t']}  {float(point['p']):+g}  {point.get('l', '')}")


if __name__ == "__main__":
    main()
