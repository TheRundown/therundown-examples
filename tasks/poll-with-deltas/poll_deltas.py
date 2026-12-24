"""Snapshot, then poll the market delta endpoint with its integer cursor (bounded).

Run: RUNDOWN_KEY=<your key> python3 poll_deltas.py [--iterations 3] [--interval N]

Follows https://docs.therundown.io/guides/efficient-polling :
  * /api/v2/markets/delta takes the INTEGER meta.delta_last_id from an events
    snapshot. (/api/v2/delta uses a different, UUID cursor; not used here.)
  * Delta polling is only for keys with KNOWN zero data delay. This script uses
    deltas only when you set RUNDOWN_ZERO_DELAY_ENTITLEMENT=1 AND the snapshot
    response explicitly says X-Data-Delay-Seconds: 0. A missing header means
    "unknown", not zero. Otherwise it repeats a narrow snapshot instead.
Standard library only.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://therundown.io/api/v2"
SPORT_ID = 4  # NBA
OFFSET = 300  # minutes behind UTC: US Eastern standard time
MARKETS = "1,41"  # full-game moneyline and its live variant; same scope in snapshot and delta
BOOKS = "19,22,23"
LIMIT = 5000  # changes in one response: 1,000 without it, 5,000 at most. Each change costs one data point.
MAX_PAGES = 20  # requests in one poll. If more is waiting, the next poll continues from the cursor.


def call(path, params, key):
    """GET and return (status, headers, json). 4xx/5xx are returned, not raised."""
    query = "&".join(f"{k}={v}" for k, v in params.items())
    request = urllib.request.Request(f"{BASE}{path}?{query}", headers={"X-TheRundown-Key": key})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.headers, json.load(response)
    except urllib.error.HTTPError as err:
        try:
            body = json.load(err)
        except ValueError:
            body = {}
        return err.code, err.headers, body


def positive_cursor(value):
    """Accept a positive integer as a number or digit string. Never substitute 0."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value) and int(value) > 0:
        return int(value)
    return None


def key_of(event_id, market_id, participant_id, participant_type, line, affiliate_id):
    return (str(event_id), str(market_id), str(participant_id), str(participant_type),
            str(line or ""), str(affiliate_id))


def snapshot(key):
    """Load a narrow snapshot into {identity: price}, with None for a closed line.
    Returns (prices, events, meta, headers, status)."""
    today = (datetime.now(timezone.utc) - timedelta(minutes=OFFSET)).date().isoformat()
    status, headers, body = call(f"/sports/{SPORT_ID}/events/{today}", {
        "offset": OFFSET, "market_ids": MARKETS, "affiliate_ids": BOOKS, "main_line": "true"}, key)
    if status != 200:
        return {}, set(), {}, headers, status
    prices, events = {}, set()
    for event in body.get("events", []):
        events.add(event["event_id"])
        for market in event.get("markets", []):
            for participant in market.get("participants", []):
                for line in participant.get("lines", []):
                    for book, quote in line.get("prices", {}).items():
                        prices[key_of(event["event_id"], market["market_id"], participant["id"],
                                      participant.get("type"), line.get("value"), book)] = (
                            None if quote.get("closed_at") else float(quote["price"]))
    return prices, events, body.get("meta", {}), headers, 200


def open_count(prices):
    return sum(price is not None for price in prices.values())


def apply_deltas(rows, events, prices):
    """Apply each row to the line with its exact identity, ignore unknown events. Returns change count."""
    changed = 0
    for row in rows:
        if str(row.get("event_id")) not in events or str(row.get("market_id")) not in MARKETS.split(","):
            continue  # delta is scoped by sport, not date: ignore events outside our snapshot
        k = key_of(row["event_id"], row["market_id"], row["participant_id"],
                   row.get("participant_type"), row.get("line"), row["affiliate_id"])
        if row.get("closed_at"):
            new = None
        elif k in prices and prices[k] is None and row.get("change_type") != "reopen":
            continue  # a change from just before the close can arrive after it; only "reopen" opens the line
        else:
            new = float(row["price"])  # delta prices are decimal strings
        changed += k not in prices or prices[k] != new
        prices[k] = new
    return changed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--interval", type=float, default=None,
                        help="seconds between polls (default 5 for deltas, 30 for snapshots)")
    args = parser.parse_args()
    key = os.environ.get("RUNDOWN_KEY")
    if not key:
        sys.exit("Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart")

    prices, events, meta, headers, status = snapshot(key)
    if status != 200:
        sys.exit(f"Snapshot failed: HTTP {status}")
    cursor = positive_cursor(meta.get("delta_last_id"))
    token = meta.get("affiliate_visibility_token")
    delay = headers.get("X-Data-Delay-Seconds")
    entitled = os.environ.get("RUNDOWN_ZERO_DELAY_ENTITLEMENT") == "1"
    use_delta = entitled and delay == "0" and cursor is not None
    print(f"snapshot: HTTP 200, {len(events)} events, {open_count(prices)} open prices, "
          f"X-Data-Delay-Seconds={delay if delay is not None else '(not sent)'}")
    print("mode: market delta" if use_delta else
          "mode: repeated narrow snapshots (delta needs known zero delay; see README)")

    interval = args.interval if args.interval is not None else (5 if use_delta else 30)
    rebootstrapped = False
    for i in range(1, args.iterations + 1):
        time.sleep(interval)
        if use_delta:
            rows = changed = 0
            for _ in range(MAX_PAGES):
                params = {"last_id": cursor, "sport_id": SPORT_ID, "market_ids": MARKETS,
                          "affiliate_ids": BOOKS, "limit": LIMIT}
                if token:
                    params["affiliate_visibility_token"] = token
                status, headers, body = call("/markets/delta", params, key)
                meta = body.get("meta", {})
                if status in (401, 403, 429):
                    sys.exit(f"stop: HTTP {status} (authorization, entitlement or rate limit)")
                if status in (400, 409) or meta.get("reset_required"):
                    if rebootstrapped:
                        sys.exit("stop: cursor error again after one fresh snapshot; investigate")
                    rebootstrapped = True
                    prices, events, meta, headers, status = snapshot(key)
                    cursor = positive_cursor(meta.get("delta_last_id"))
                    token = meta.get("affiliate_visibility_token")
                    if status != 200 or cursor is None or headers.get("X-Data-Delay-Seconds") != "0":
                        sys.exit("stop: could not re-bootstrap")
                    print(f"poll {i}: cursor rejected; fresh snapshot, cursor={cursor}")
                    break
                if status != 200:
                    sys.exit(f"stop: HTTP {status}")
                rows += len(body.get("deltas", []))
                changed += apply_deltas(body.get("deltas", []), events, prices)
                new_cursor = positive_cursor(meta.get("delta_last_id"))
                if new_cursor is None:
                    sys.exit("stop: response had no valid delta_last_id")
                cursor = new_cursor
                token = meta.get("affiliate_visibility_token", token)
                # Go by has_more, not by the number of rows: a response can be
                # empty while more is waiting further along the feed.
                if not meta.get("has_more"):
                    break
            print(f"poll {i}: {rows} rows, {changed} changed, "
                  f"has_more={meta.get('has_more')}, open prices={open_count(prices)}")
        else:
            fresh, events, _, _, status = snapshot(key)
            if status != 200:
                sys.exit(f"stop: HTTP {status}")
            changed = sum(1 for k, v in fresh.items() if prices.get(k) != v) + sum(1 for k in prices if k not in fresh)
            prices = fresh
            print(f"poll {i}: snapshot, {changed} prices changed, open prices={open_count(prices)}")


if __name__ == "__main__":
    main()
