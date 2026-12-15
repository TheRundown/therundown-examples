"""Make one keyed request and print the usage and entitlement headers.

Run: RUNDOWN_KEY=<your key> python3 response_headers.py
A header the server did not send prints as "(not sent)". Missing is not zero:
for example, a missing X-Data-Delay-Seconds means the delay is unknown.
"""
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

# Headers named in https://docs.therundown.io/rate-limits (Usage Headers).
HEADERS = [
    "X-Datapoints", "X-Datapoints-Used", "X-Datapoints-Remaining", "X-Datapoints-Limit",
    "X-Datapoints-Period", "X-Datapoints-Reset", "X-Tier", "X-Rate-Limit",
    "X-Data-Delay-Seconds", "X-Bookmakers", "X-Periods", "X-History-Access",
    "X-Live-Odds-Access", "X-Websocket-Access",
]

key = os.environ.get("RUNDOWN_KEY")
if not key:
    sys.exit("Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart")

OFFSET = 300  # minutes behind UTC: US Eastern standard time
today = (datetime.now(timezone.utc) - timedelta(minutes=OFFSET)).date().isoformat()
url = (f"https://therundown.io/api/v2/sports/4/events/{today}"
       f"?offset={OFFSET}&affiliate_ids=19,22,23&market_ids=1&main_line=true&hide_closed=true")
request = urllib.request.Request(url, headers={"X-TheRundown-Key": key})
with urllib.request.urlopen(request, timeout=15) as response:
    print(f"HTTP {response.status}")
    for name in HEADERS:
        print(f"{name + ':':<26} {response.headers.get(name, '(not sent)')}")
