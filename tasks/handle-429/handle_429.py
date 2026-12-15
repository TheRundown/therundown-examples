"""Detect HTTP 429 and back off, then give up cleanly.

Run: RUNDOWN_KEY=<your key> python3 handle_429.py
Standard library only. Policy, from https://docs.therundown.io/rate-limits :
  * A burst-limit 429 carries a short Retry-After (usually 1 second): wait that long.
  * A data-point cap 429 ("... limit reached") is a billing window, not a short
    retry: stop and report the reset instead of sleeping for hours.
  * If Retry-After is missing or unusable, use bounded exponential backoff with jitter.
"""
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://therundown.io/api/v2"
OFFSET = 300  # minutes behind UTC: US Eastern standard time


class GaveUp(Exception):
    """Raised when the request cannot be completed within the retry budget."""


def retry_delay(headers, attempt, max_wait, rng=random.random):
    """Seconds to wait before the next try. Honour Retry-After when it is a number."""
    raw = headers.get("Retry-After")
    try:
        advised = float(raw) if raw is not None else None
    except ValueError:
        advised = None  # an HTTP-date form; fall back to our own backoff
    if advised is not None and advised >= 0:
        return advised + rng() * 0.25  # small jitter so clients do not retry in lockstep
    return min(max_wait, 2 ** attempt) * (0.5 + rng() / 2)  # exponential, jittered, bounded


def get_json(url, key, max_attempts=5, max_wait=30, sleep=time.sleep, log=print):
    """GET url with the key header. Retry on 429; raise GaveUp when out of budget."""
    for attempt in range(1, max_attempts + 1):
        request = urllib.request.Request(url, headers={"X-TheRundown-Key": key})
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                log(f"attempt {attempt}: HTTP {response.status}")
                return json.load(response)
        except urllib.error.HTTPError as err:
            if err.code != 429:
                raise  # 4xx/5xx other than 429 are not retried here
            try:
                message = json.load(err).get("error", "")
            except (ValueError, OSError):
                message = ""
            retry_after = err.headers.get("Retry-After")
            headers = err.headers
            err.close()
            if "limit reached" in message:  # daily or monthly data-point cap
                raise GaveUp(f"{message}; Retry-After={retry_after}s. "
                             "Wait for the window to reset or upgrade.") from None
            wait = retry_delay(headers, attempt, max_wait)
            if wait > max_wait:
                raise GaveUp(f"Retry-After {wait:.0f}s exceeds the {max_wait}s budget") from None
            log(f"attempt {attempt}: HTTP 429 ({message or 'rate limited'}); waiting {wait:.2f}s")
            sleep(wait)
    raise GaveUp(f"still rate limited after {max_attempts} attempts")


def main():
    key = os.environ.get("RUNDOWN_KEY")
    if not key:
        sys.exit("Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart")
    today = (datetime.now(timezone.utc) - timedelta(minutes=OFFSET)).date().isoformat()
    url = (f"{BASE}/sports/4/events/{today}"
           f"?offset={OFFSET}&affiliate_ids=19,22,23&market_ids=1&main_line=true&hide_closed=true")
    try:
        body = get_json(url, key)
    except GaveUp as reason:
        sys.exit(f"Gave up: {reason}")
    print(f"OK: {len(body.get('events', []))} events")


if __name__ == "__main__":
    main()
