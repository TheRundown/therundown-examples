"""The smallest keyed V2 request: today's NBA moneylines from three books.

Run: RUNDOWN_KEY=<your key> python3 first_request.py
Standard library only. If no NBA events come back, try another sport id
(see GET /api/v2/sports).
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

key = os.environ.get("RUNDOWN_KEY")
if not key:
    sys.exit("Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart")

OFFSET = 300  # minutes behind UTC: US Eastern standard time
today = (datetime.now(timezone.utc) - timedelta(minutes=OFFSET)).date().isoformat()
url = (
    f"https://therundown.io/api/v2/sports/4/events/{today}"
    f"?offset={OFFSET}&affiliate_ids=19,22,23&market_ids=1&main_line=true&hide_closed=true"
)
request = urllib.request.Request(url, headers={"X-TheRundown-Key": key})
with urllib.request.urlopen(request, timeout=15) as response:
    body = json.load(response)
    print(f"HTTP {response.status}  X-Datapoints: {response.headers.get('X-Datapoints')}"
          f"  X-Data-Delay-Seconds: {response.headers.get('X-Data-Delay-Seconds', '(not sent)')}")

events = body.get("events", [])
if not events:
    print(f"No NBA games on {today}. Try another date or sport ID.")
for event in events[:3]:
    away, home = (team["name"] for team in event["teams"][:2])
    print(f"\n{away} @ {home}  ({event['event_date']})")
    for market in event.get("markets", []):
        for participant in market["participants"]:
            for line in participant["lines"]:
                for book, quote in line["prices"].items():
                    if quote.get("closed_at"):
                        continue  # V2 marks a closed price with closed_at
                    print(f"  {participant['name']:<24} book {book}  {quote['price']:+}")
