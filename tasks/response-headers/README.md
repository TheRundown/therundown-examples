# Response headers

One keyed request, then print the usage and entitlement headers the docs name. A header the server did not send prints as `(not sent)`.

| File | Run |
| --- | --- |
| `response_headers.py` | `python3 response_headers.py` |
| `response-headers.ts` | `npx --yes tsx response-headers.ts` (Node 18+) |
| `go/main.go` | `cd go && go run .` |
| `rust/` | `cd rust && cargo run --release -q` |

```bash
export RUNDOWN_KEY='<your API key>'
python3 response_headers.py
```

## Plan

Works on any plan. Which headers you see, and their values, depend on your key; see [Rate Limits by Plan](https://docs.therundown.io/rate-limits).

## What each header means

From [Rate Limits by Plan, Usage Headers](https://docs.therundown.io/rate-limits):

| Header | Meaning |
| --- | --- |
| `X-Datapoints` | Data points consumed by this response. Omitted on non-billable responses. |
| `X-Datapoints-Used` | Total data points used in the current billing window. |
| `X-Datapoints-Remaining` | Included data points left before the next reset. |
| `X-Datapoints-Limit` | Included data points for the current window. |
| `X-Datapoints-Period` | Window cadence: `daily` (Free), `weekly` or `monthly`. |
| `X-Datapoints-Reset` | ISO 8601 time the current window resets. |
| `X-Tier` | Your subscription tier. |
| `X-Rate-Limit` | Allowed requests per second for this key. |
| `X-Data-Delay-Seconds` | Delay applied to returned data for this key. |
| `X-Bookmakers` | Sportsbook IDs this key can access, or `all`. |
| `X-Periods` | Period IDs this key can access, or `all`. |
| `X-History-Access` | Whether this key can access historical line data. |
| `X-Live-Odds-Access` | Whether this key can access live odds. |
| `X-Websocket-Access` | Whether this key can connect to WebSocket feeds. |

Free keys also get `X-Datapoints-Monthly-*` headers for the second cap. A missing or invalid `X-Data-Delay-Seconds` means the delay is unknown, not zero ([Efficient Polling](https://docs.therundown.io/guides/efficient-polling)).

For event responses, data points are `2 x returned events + returned prices` (plus one per event carrying `live_game_state`).

## Sample output

Trimmed real output from one run with a shared test key. That key's responses carried `X-Datapoints` and none of the entitlement headers, so most lines show `(not sent)`. A key on an active plan receives the full set; the [docs example](https://docs.therundown.io/rate-limits#usage-headers) shows values such as `X-Tier: starter` and `X-Data-Delay-Seconds: 60`.

```text
HTTP 200
X-Datapoints:              38
X-Datapoints-Used:         (not sent)
X-Tier:                    (not sent)
X-Data-Delay-Seconds:      (not sent)
```
