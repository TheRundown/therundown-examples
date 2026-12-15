"""Print today's open NBA moneylines. Requires RUNDOWN_KEY and requests.

Run: python fetch_events.py. If today is empty, use a date from the schedule.
Prices and source coverage depend on your plan; Free is delayed pre-match only.
"""
from v2 import BOOKS, OFFSET, Client, moneylines, today


def main():
    date = today()
    body = Client().get(f"/sports/4/events/{date}", {
        "offset": OFFSET, "affiliate_ids": ",".join(BOOKS), "market_ids": "1",
        "main_line": "true", "hide_closed": "true",
    })
    events = body.get("events") or []
    if not events:
        print(f"No NBA events on {date}; check the schedule.")
    for event in events:
        print(f"\n{event['event_id']} ({event['event_date']})")
        for row in moneylines(event):
            print(f"  {row['participant']} | {BOOKS[row['book']]} | "
                  f"market {row['market_id']} period {row['period_id']} | {row['price']:+g}")


if __name__ == "__main__":
    main()
