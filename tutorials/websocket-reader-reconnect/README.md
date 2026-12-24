# WebSocket reader that reconnects: backoff, jitter and resync

A WebSocket connection will drop sooner or later: a network blip, a server deploy, the connection reaching its maximum lifetime. This walkthrough explains how a reader should respond. The runnable code is in [`tasks/websocket-reconnect`](../../tasks/websocket-reconnect) (Python and TypeScript).

**Plan:** WebSocket access requires Ultra or above. The docs describe real-time odds updates over the stream as sub-second on the real-time tiers; see [Latency & Freshness](https://docs.therundown.io/reference/latency-and-freshness.md). One connection at a time is allowed on Ultra, shared across all WebSocket routes on the account. See [Connection limits](https://docs.therundown.io/api-reference/v2/websocket-connection-limits.md) and [Rate Limits by Plan](https://docs.therundown.io/rate-limits.md).

Docs: [WebSocket Streaming guide](https://docs.therundown.io/guides/websocket-streaming.md) | [API overview](https://therundown.io/api)

## The stream

Connect from server-side code to `wss://therundown.io/api/v2/ws/markets` and send the key in the `X-TheRundown-Key` header. Filters go in the query string (`sport_ids`, `market_ids`, `affiliate_ids`, `main_line`). Each message is JSON with `meta` and `data`. A price change looks like `meta.type = "market_price"`; a heartbeat (`meta.type = "heartbeat"`) arrives every 15 seconds and is free.

## Step 1: know why you were disconnected

The server sends a structured close: a status code and a reason of the form `<cause>:<client_guidance>`. A few from the [close codes table](https://docs.therundown.io/api-reference/v2/websocket.md#close-codes-and-reasons):

| Reason | What to do |
| - | - |
| `max_lifetime:reconnect_normally` | Reconnect immediately. |
| `server_draining:reconnect_and_catchup` | Reconnect immediately, then catch up. |
| `server_shutdown:retry_with_backoff` | Reconnect with jittered backoff, then catch up. |
| `buffer_overflow:reconnect_and_catchup` | You fell behind. Reconnect, tighten filters, catch up. |
| `quota_exceeded:do_not_reconnect_until_reset` | Stop. Wait for the quota to reset or change plan. |
| `credential_revoked:do_not_reconnect` | Stop. Check the key. |

Rule of thumb: if the reason says `do_not_reconnect`, do not. Otherwise reconnect.

## Step 2: back off with jitter

If every client retries at the same instant, a server restart becomes a stampede. The docs recommend:

1. start at 1 second and double on each failure, up to a cap of 30 seconds;
2. add a random amount (jitter) so clients spread out;
3. reset the delay to 1 second once a connection is up and delivering data.

```python
base = min(1.0 * 2 ** attempt, 30.0)
delay = min(base + random.uniform(0, 1), 30.0)
```

Against a local stub that closed three connections in a row, the waits were 1.9, 3.0 and 5.0 seconds (see [`sample-output.txt`](./sample-output.txt)).

## Step 3: honor the connection limit

When an account is at its cap, the upgrade is rejected with HTTP `429` and a `Retry-After` header. Wait at least that long. A clean close frees the slot immediately; an unclean disconnect can hold it for up to 60 seconds until the server notices. That is why the reader closes its socket cleanly before it exits, and why a reconnect loop that ignores `Retry-After` just keeps failing.

## Step 4: detect a dead connection

A silent connection is not always a healthy one. Heartbeats arrive every 15 seconds, so if no frame at all (heartbeats included) arrives for 30 seconds or more, the docs advise treating the connection as dead and reconnecting.

## Step 5: resume state with a REST snapshot

The stream carries changes, not a replay of what you missed. After a reconnect, fetch current state from REST before trusting your local board. Connect first, then fetch: the other way round, you miss the changes in between. The reader does this with a narrow request (one sport, one market, the books you watch, `main_line=true`, `hide_closed=true`) so the cost stays small; in the saved TypeScript run it returned 1 event for 8 data points. A full client would replace its in-memory prices with the snapshot and then apply stream changes on top. With `main_line=true`, it keeps one line for each side of a market at each sportsbook, not one for each `id`: see [Follow Main Lines](https://docs.therundown.io/api-reference/v2/websocket#follow-main-lines). [Building an Odds Screen](https://docs.therundown.io/guides/building-odds-screen) has a whole program.

## Step 6: bound the loop

The example exits after a number of seconds or messages so that it never leaves an open connection behind. In production you would run until stopped, but keep the same shutdown habit: close cleanly when you are done.

## Try it

```bash
cd ../../tasks/websocket-reconnect
export RUNDOWN_KEY='<your API key>'
python ws_reconnect.py --seconds 18 --drop-after-seconds 5
```

## What the sample shows

[`sample-output.txt`](./sample-output.txt) holds three real runs: the Python reader against the live endpoint with one client-side forced close (code `4000`), the TypeScript reader with the same flags, and the Python reader against a local stub that closed three connections with code `1011`. The forced close demonstrates the reconnect and resync path without a real outage; the stub demonstrates the growing delay. The runs were short, so only some of them contain price frames, and prematch lines can be quiet.
