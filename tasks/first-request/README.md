# First request

The smallest keyed V2 request: today's NBA moneylines (`market_ids=1`) from DraftKings, BetMGM and FanDuel (`affiliate_ids=19,22,23`), printing three events and their open prices. Closed prices (a non-empty `closed_at`) are skipped.

| File | Run |
| --- | --- |
| `first_request.py` | `python3 first_request.py` |
| `first-request.ts` | `npx --yes tsx first-request.ts` (Node 18+, built-in `fetch`) |
| `go/main.go` | `cd go && go run .` (standard library) |
| `rust/` | `cd rust && cargo run --release -q` (reqwest blocking, rustls) |
| `first-request.sh` | `bash first-request.sh` (curl and jq) |

Every version reads the key from `RUNDOWN_KEY` and sends it in the `X-TheRundown-Key` header:

```bash
export RUNDOWN_KEY='<your API key>'
python3 first_request.py
```

Get a key at [therundown.io/api](https://therundown.io/api).

## Plan

Works on the Free plan. Free data is delayed 5 minutes and limited to 1 request per second; see [Rate Limits by Plan](https://docs.therundown.io/rate-limits) for the books, delay and caps on each plan.

## Sample output

Trimmed real output from one run (Python):

```text
HTTP 200  X-Datapoints: 38  X-Data-Delay-Seconds: (not sent)

Phoenix @ Houston  (2026-12-06T20:30:00Z)
  Phoenix Suns             book 19  +341
  Phoenix Suns             book 22  +350
  Phoenix Suns             book 23  +350
  Houston Rockets          book 19  -438
  Houston Rockets          book 22  -450
  Houston Rockets          book 23  -450
```

Earlier games on the same date can print with no prices once their moneylines have closed. On a day without NBA games, the program says so, and `X-Datapoints` is missing because the request used no data points. `X-Data-Delay-Seconds` prints `(not sent)` when the server does not include that header on the response; see [response-headers](../response-headers).

## No key: the public delayed route

`GET https://therundown.io/api/v2/public/odds/{sport_id}` needs no key. The [docs](https://docs.therundown.io/api-reference/generated/v2-public/get-public-delayed-odds.md) describe it as keyless, deliberately limited odds delayed by at least 10 minutes, for books 19, 22 and 23, at most 40 events per sport. It ignores scope filters such as `market_ids`, so the response shape differs from the keyed route.

```bash
curl -s https://therundown.io/api/v2/public/odds/4 | jq '.meta | {delay_seconds, books: [.books[].name]}'
```

```json
{ "delay_seconds": 600, "books": ["BetMGM", "DraftKings", "FanDuel"] }
```

Next: [response-headers](../response-headers), [handle-429](../handle-429), [docs.therundown.io](https://docs.therundown.io).
