# Task: a WebSocket reader that reconnects

A bounded reader for the V2 Markets WebSocket that reconnects with exponential backoff and jitter when the connection closes or errors. It runs for N seconds or until M price frames, prints one compact line per message, then exits.

Python: [`ws_reconnect.py`](./ws_reconnect.py). TypeScript (Node 18): [`ws-reconnect.ts`](./ws-reconnect.ts). In Go and Rust the SDK reconnects for you: [Go](https://github.com/TheRundown/therundown-go/tree/main/examples/stream-markets), [Rust](https://github.com/TheRundown/therundown-rust/blob/main/examples/stream_markets.rs). The walkthrough of why it works this way is in [`tutorials/websocket-reader-reconnect`](../../tutorials/websocket-reader-reconnect).

## Plan and limits (from the docs)

- **Plan:** WebSocket access requires **Ultra or above**. Free, Starter and Pro keys are rejected at upgrade time with HTTP `403`. See the [WebSocket reference](https://docs.therundown.io/api-reference/v2/websocket.md).
- **Connection limit:** concurrent connections are capped per account, and all WebSocket routes share one counter (Ultra 1, Super 3, Mega 5, Max 10, Enterprise 50). Keys on the same account share the allowance. Over the cap, the upgrade fails with HTTP `429` and a `Retry-After` header. See [Connection limits](https://docs.therundown.io/api-reference/v2/websocket-connection-limits.md).
- **Auth:** send `X-TheRundown-Key` in the upgrade request from server-side code; the examples read it from `RUNDOWN_KEY`. Browsers cannot set that header, so proxy browser clients through your own backend.
- **Cost:** pushed messages are metered as data points. Heartbeats are free. Keep the filters narrow.

## Run it

Python 3.10+:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export RUNDOWN_KEY='<your API key>'
python ws_reconnect.py --seconds 18 --max-messages 40
python ws_reconnect.py --seconds 18 --drop-after-seconds 5   # closes once itself to show the reconnect path
```

TypeScript on Node 18:

```bash
npm install
export RUNDOWN_KEY='<your API key>'
npx tsx ws-reconnect.ts --seconds 18 --max-messages 40
npx tsx ws-reconnect.ts --seconds 18 --drop-after-seconds 5
```

Both connect to `wss://therundown.io/api/v2/ws/markets?sport_ids=4&market_ids=1,2,3&affiliate_ids=19,22,23&main_line=true`. Flags: `--sport`, `--books`, `--seconds`, `--max-messages`, `--drop-after-seconds`, `--url` (point at a local stub server).

Run one reader at a time. A second concurrent connection on an Ultra account gets a `429`.

## What it does

| Situation | Behavior |
| - | - |
| Connection closes or errors | Wait `min(1s * 2^n, 30s)` plus up to 1s of random jitter, then reconnect. |
| Frames arrive on a connection | The backoff resets to 1s. |
| Close reason `max_lifetime:reconnect_normally` or `server_draining:...` | Reconnect after under a second (the docs say to reconnect immediately). |
| Upgrade rejected with `Retry-After` | Wait that long plus jitter. |
| HTTP `401` or `403` | Stop. The key or plan is the problem. |
| Close reason containing `do_not_reconnect` | Stop (quota exhausted, account suspended or key revoked). |
| No frame for 30 seconds | Treat as dead and reconnect (the docs advise this; heartbeats arrive every 15 seconds). |
| After each reconnect | As soon as the connection is open, one narrow REST snapshot is fetched and counted, because updates sent while you were away are not replayed. |

The URL printed at startup has no key in it, and error text passes through a redaction helper so a key can never reach the terminal.

## How the reconnect was exercised

Two checks were run, one at a time:

1. **Real endpoint, forced close.** With `--drop-after-seconds 3` the client closes its own socket once (close code `4000`), then reconnects, runs the REST resync, and continues. This is a client-side close, not a real network failure, so the real server never saw a failed upgrade.
2. **Local stub server.** A tiny local WebSocket server closed the first three connections with code `1011` and then sent frames. The reader waited about 2, 3 and 5 seconds between attempts (backoff steps 0, 1, 2 plus jitter) and then read the frames. The output is in [`tutorials/websocket-reader-reconnect/sample-output.txt`](../../tutorials/websocket-reader-reconnect/sample-output.txt).

The `429` and `Retry-After` branch is written to the documented response but was not triggered against the real service, to avoid hitting the connection cap.

## Notes

- This reader logs price changes. It does not build a complete board. For that, connect first, then load a list from REST and apply the stream on top; [Building an Odds Screen](https://docs.therundown.io/guides/building-odds-screen) has a whole program.
- A frame with `closed_at` closes the line. Its `price` is still the last price, so the reader prints `closed` instead.
- The request uses `main_line=true`. No frame tells you that a line is no longer the main line. If you save prices, keep one line for each side of a market at each sportsbook, not one for each `id`: see [Follow Main Lines](https://docs.therundown.io/api-reference/v2/websocket#follow-main-lines).
- The TypeScript reader turns compression off with `perMessageDeflate: false`. The `ws` package asks for compressed messages by default, and Node.js unpacks them slowly. On a large stream, your prices can then come late, without an error. See [Check That You Keep Up](https://docs.therundown.io/guides/websocket-streaming#check-that-you-keep-up).
- Connections have a maximum lifetime (1 hour plus up to 15 minutes of jitter on this endpoint), after which the server closes with `max_lifetime:reconnect_normally`. A long-running reader should expect that.
