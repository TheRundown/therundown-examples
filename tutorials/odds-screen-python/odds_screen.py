"""Terminal odds screen: one sport, one date, moneyline / spread / total per book.

Usage:
    export RUNDOWN_KEY='<your API key>'
    python odds_screen.py --sport 4 --refreshes 3 --interval 20

Each refresh makes one events request (market_ids 1,2,3 plus the in-play
twins 41,42,43, main lines only, closed prices hidden). The loop is bounded by
--refreshes, so the script always exits.
"""
import argparse
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

API = "https://therundown.io/api/v2"
DEFAULT_BOOKS = "19,22,23"  # DraftKings, BetMGM, FanDuel
OFFSET = 300  # minutes behind UTC: US Eastern standard time
# In-play twins map onto the prematch market they mirror.
MARKET_KIND = {1: "ml", 41: "ml", 2: "spread", 42: "spread", 3: "total", 43: "total"}


def get(path, key, params=None):
    resp = requests.get(
        API + path,
        params=params,
        headers={"X-TheRundown-Key": key},
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()


def book_names(key):
    """affiliate_id -> display name, from GET /api/v2/affiliates."""
    data = get("/affiliates", key)
    return {str(a["affiliate_id"]): a["affiliate_name"] for a in data.get("affiliates", [])}


def fmt_price(price):
    try:
        p = float(price)
    except (TypeError, ValueError):
        return "-"
    if p == 0.0001:  # off-board sentinel; never show it
        return "-"
    return f"{p:+.0f}"


def open_quote(prices, book):
    """Return the book's open price object, or None if missing or closed."""
    quote = prices.get(book)
    if not quote or quote.get("closed_at"):
        return None
    return quote


def event_rows(event, books):
    """Build {book: {ml_away, ml_home, spread_away, spread_home, over, under}}."""
    away_id = home_id = None
    for team in event.get("teams", []):
        if team.get("is_away"):
            away_id = team["team_id"]
        if team.get("is_home"):
            home_id = team["team_id"]
    rows = {b: {} for b in books}
    # Process prematch ids first so a live twin, when present, overrides.
    markets = event.get("markets") or []
    for market in [m for m in markets if m["market_id"] <= 3] + [m for m in markets if m["market_id"] > 3]:
        kind = MARKET_KIND.get(market["market_id"])
        if not kind:
            continue
        for part in market.get("participants") or []:
            if kind == "total":
                side = {9: "over", 10: "under"}.get(part["id"])
            else:
                side = {away_id: "away", home_id: "home"}.get(part["id"])
            if not side:
                continue
            for line in part.get("lines") or []:
                for book in books:
                    quote = open_quote(line.get("prices") or {}, book)
                    if not quote:
                        continue
                    text = fmt_price(quote.get("price"))
                    if kind == "ml":
                        rows[book][f"ml_{side}"] = text
                    elif kind == "spread":
                        rows[book][f"spread_{side}"] = f"{line.get('value', '?')} {text}"
                    else:
                        prefix = "o" if side == "over" else "u"
                        rows[book][side] = f"{prefix}{line.get('value', '?')} {text}"
    return rows


COLS = [
    ("Book", None),
    ("ML away", "ml_away"),
    ("ML home", "ml_home"),
    ("Spread away", "spread_away"),
    ("Spread home", "spread_home"),
    ("Over", "over"),
    ("Under", "under"),
]


def render(events, books, names, limit=3):
    out = []
    shown = 0
    for event in events:
        if shown >= limit:
            break
        teams = event.get("teams") or []
        away = next((t["name"] for t in teams if t.get("is_away")), "?")
        home = next((t["name"] for t in teams if t.get("is_home")), "?")
        status = (event.get("score") or {}).get("event_status", "")
        rows = event_rows(event, books)
        if not any(rows.values()):
            continue
        shown += 1
        out.append(f"{away} @ {home}  [{event.get('event_date', '')}  {status}]")
        table = [[h for h, _ in COLS]]
        for book in books:
            if not rows[book]:
                continue
            table.append([names.get(book, book)] + [rows[book].get(k, "-") for _, k in COLS[1:]])
        widths = [max(len(r[i]) for r in table) for i in range(len(COLS))]
        for r in table:
            out.append("  " + "  ".join(c.ljust(w) for c, w in zip(r, widths)))
        out.append("")
    return "\n".join(out) if out else "No events with open prices for this scope."


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sport", type=int, default=4, help="sport id (default 4, NBA)")
    ap.add_argument("--date", default=None, help="US Eastern date YYYY-MM-DD (default today)")
    ap.add_argument("--books", default=DEFAULT_BOOKS, help="affiliate ids, comma separated")
    ap.add_argument("--refreshes", type=int, default=3, help="number of refreshes (bounded)")
    ap.add_argument("--interval", type=float, default=20, help="seconds between refreshes")
    ap.add_argument("--limit", type=int, default=3, help="max events to print")
    args = ap.parse_args()

    key = os.environ.get("RUNDOWN_KEY")
    if not key:
        sys.exit("Set RUNDOWN_KEY first; see https://docs.therundown.io/quickstart")
    date = args.date or (datetime.now(timezone.utc) - timedelta(minutes=OFFSET)).date().isoformat()
    books = [b.strip() for b in args.books.split(",") if b.strip()]
    names = book_names(key)

    for n in range(1, args.refreshes + 1):
        data = get(
            f"/sports/{args.sport}/events/{date}",
            key,
            {
                "offset": OFFSET,
                "market_ids": "1,2,3,41,42,43",
                "affiliate_ids": ",".join(books),
                "main_line": "true",
                "hide_closed": "true",
            },
        )
        stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
        print(f"--- refresh {n}/{args.refreshes} at {stamp} UTC  sport {args.sport}  {date} ---")
        print(render(data.get("events", []), books, names, args.limit))
        if n < args.refreshes:
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
