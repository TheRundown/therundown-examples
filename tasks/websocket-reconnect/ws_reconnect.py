"""Bounded WebSocket reader with reconnect: exponential backoff plus jitter.

Ultra plan or above (WebSocket access). One concurrent connection on Ultra,
shared by every WebSocket route on the account, so run one reader at a time.

    export RUNDOWN_KEY='<your API key>'
    python ws_reconnect.py --seconds 18 --max-messages 40
    python ws_reconnect.py --seconds 18 --drop-after-seconds 6   # exercise the reconnect path once

The script stops after --seconds, or after --max-messages price frames,
whichever comes first.
"""
import argparse
import asyncio
import json
import os
import random
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

import websockets
from websockets.exceptions import ConnectionClosed, InvalidStatus

BASE = "wss://therundown.io/api/v2/ws/markets"
REST = "https://therundown.io/api/v2"
OFFSET = 300  # minutes behind UTC: US Eastern standard time
BACKOFF_START, BACKOFF_CAP = 1.0, 30.0
IDLE_LIMIT = 30  # docs: no frame (heartbeats included) for 30s+ means a dead connection


def redact(text, key):
    """Never let the key reach the terminal, even inside a library error string."""
    return str(text).replace(key, "***") if key else str(text)


def stamp():
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


def say(msg):
    print(f"{stamp()}  {msg}", flush=True)


def fetch_snapshot(key, sport, books):
    """Resync step: one narrow REST snapshot after a reconnect."""
    date = (datetime.now(timezone.utc) - timedelta(minutes=OFFSET)).date().isoformat()
    url = (f"{REST}/sports/{sport}/events/{date}?offset={OFFSET}&market_ids=1&affiliate_ids={books}"
           "&main_line=true&hide_closed=true")
    req = urllib.request.Request(url, headers={"X-TheRundown-Key": key})
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = json.load(resp)
        cost = resp.headers.get("X-Datapoints", "?")
    events = body.get("events", [])
    return len(events), cost


def format_frame(msg):
    d = msg["data"]
    prev = d.get("previous_price")
    price = "closed" if d.get("closed_at") else d.get("price")  # a closed line keeps its last price
    return (f"event={str(d.get('event_id', '?'))[:8]} book={d.get('affiliate_id')} "
            f"market={d.get('market_id')} line={d.get('line')} price={price} (was {prev})")


class Stop(Exception):
    """Raised when the server tells us not to come back."""


async def run_once(url, key, state, args, resync):
    async with websockets.connect(url, additional_headers={"X-TheRundown-Key": key},
                                  open_timeout=10) as ws:
        say(f"connected (attempt {state['attempt'] + 1})")
        if resync:  # after connecting, so that no change falls in between; new frames wait
            try:
                n, cost = await asyncio.to_thread(fetch_snapshot, key, args.sport, args.books)
                say(f"resync: REST snapshot returned {n} events (X-Datapoints {cost})")
            except OSError as err:
                say(f"resync failed: {redact(err, key)}")
        opened = time.monotonic()
        dropped = False
        while True:
            if time.monotonic() >= state["deadline"] or state["messages"] >= args.max_messages:
                await ws.close(1000, "done")
                state["done"] = True
                return
            if args.drop_after_seconds and not state["dropped"] and \
                    time.monotonic() - opened >= args.drop_after_seconds:
                state["dropped"] = True
                say("forced close for the demo (client side, not a network failure)")
                await ws.close(4000, "demo")
                say("closed: code=4000 reason=demo")
                return
            wait = min(1.0, max(0.05, state["deadline"] - time.monotonic()))
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=wait)
            except asyncio.TimeoutError:
                if time.monotonic() - state["last_frame"] > IDLE_LIMIT:
                    say("no frame for 30s, treating the connection as dead")
                    await ws.close()
                    return
                continue
            state["last_frame"] = time.monotonic()
            state["attempt"] = 0  # a live connection that delivers frames resets the backoff
            msg = json.loads(raw)
            kind = (msg.get("meta") or {}).get("type")
            if kind == "heartbeat":
                say("heartbeat")
            elif kind == "market_price":
                state["messages"] += 1
                say(f"[{state['messages']}] " + format_frame(msg))


def plan_delay(state, close_code, reason, retry_after):
    """Return seconds to wait before the next attempt, or raise Stop."""
    if "do_not_reconnect" in (reason or ""):
        raise Stop(f"server said do not reconnect ({reason})")
    if retry_after is not None:
        return float(retry_after) + random.uniform(0, 1)
    if reason in ("max_lifetime:reconnect_normally", "server_draining:reconnect_and_catchup"):
        return random.uniform(0, 1)  # documented as reconnect immediately
    base = min(BACKOFF_START * 2 ** state["attempt"], BACKOFF_CAP)
    return min(base + random.uniform(0, 1), BACKOFF_CAP)


async def main_async(args, key):
    query = f"sport_ids={args.sport}&market_ids=1,2,3&affiliate_ids={args.books}&main_line=true"
    url = args.url or f"{BASE}?{query}"
    state = {"attempt": 0, "messages": 0, "done": False, "dropped": False,
             "deadline": time.monotonic() + args.seconds, "last_frame": time.monotonic()}
    say(f"endpoint {redact(url.split('?')[0], key)}  filters {query}")
    first = True
    while not state["done"] and time.monotonic() < state["deadline"]:
        close_code = reason = retry_after = None
        try:
            resync, first = not first, False
            await run_once(url, key, state, args, resync)
            if state["done"]:
                break
            close_code, reason = 4000, "demo"
        except InvalidStatus as err:
            code = err.response.status_code
            retry_after = err.response.headers.get("Retry-After")
            say(f"upgrade rejected: HTTP {code}")
            if code in (401, 403):
                say("auth or plan problem; reconnecting will not help, stopping")
                return 2
        except ConnectionClosed as err:
            close_code = err.rcvd.code if err.rcvd else None
            reason = err.rcvd.reason if err.rcvd else None
            say(f"closed: code={close_code} reason={reason}")
        except (OSError, asyncio.TimeoutError, websockets.WebSocketException) as err:
            say(f"connection error: {type(err).__name__}: {redact(err, key)}")
        try:
            delay = plan_delay(state, close_code, reason, retry_after)
        except Stop as stop:
            say(str(stop))
            return 3
        remaining = state["deadline"] - time.monotonic()
        if remaining <= 0:
            break
        delay = min(delay, remaining)
        say(f"reconnecting in {delay:.1f}s (backoff step {state['attempt']})")
        state["attempt"] += 1
        await asyncio.sleep(delay)
    say(f"done: {state['messages']} price frames")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seconds", type=float, default=20)
    ap.add_argument("--max-messages", type=int, default=50)
    ap.add_argument("--sport", type=int, default=4)
    ap.add_argument("--books", default="19,22,23")
    ap.add_argument("--drop-after-seconds", type=float, default=0,
                    help="close the socket once after N seconds to show the reconnect path")
    ap.add_argument("--url", help="override the endpoint (for a local stub server)")
    args = ap.parse_args()
    key = os.environ.get("RUNDOWN_KEY")
    if not key:
        sys.exit("Set RUNDOWN_KEY first; see https://docs.therundown.io/guides/websocket-streaming")
    sys.exit(asyncio.run(main_async(args, key)))


if __name__ == "__main__":
    main()
