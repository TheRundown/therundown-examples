# TheRundown code examples

Examples and tutorials for the [TheRundown sports data API](https://therundown.io/api) in Python, TypeScript, Go, Rust, and cURL. Full documentation: [docs.therundown.io](https://docs.therundown.io).

[Get started](https://therundown.io/docs/quickstart). The Free plan includes 20,000 data points per UTC day and 200,000 per UTC month, with no credit card required.

```
GET https://therundown.io/api/v2/sports/{sport_id}/events/{YYYY-MM-DD}
    ?offset=300
    &affiliate_ids=19,22,23
    &market_ids=1,2,3
    &main_line=true
    &hide_closed=true
X-TheRundown-Key: {YOUR_KEY}
```

`offset` is in minutes behind UTC. With 300 the day starts at midnight Eastern standard time, so `{YYYY-MM-DD}` is the date in the eastern United States. Without it the day starts at midnight UTC, and an evening game in the United States is usually on the next date. Every dated example here sends 300.

This bounded request selects three books and three markets and asks for main lines with closed prices hidden. Authenticate with the `X-TheRundown-Key` header; the examples read the value from `RUNDOWN_KEY`.

## Tasks

One folder per task, each with its own README (including the plan it needs) and runnable files.

| Task | Languages |
| --- | --- |
| [First request](./tasks/first-request) | Python, TypeScript, Go, Rust, cURL |
| [Read the response headers](./tasks/response-headers) (`X-Datapoints`, `X-Data-Delay-Seconds`) | Python, TypeScript, Go, Rust |
| [Handle a 429](./tasks/handle-429) | Python |
| [Poll with deltas](./tasks/poll-with-deltas) | Python |
| [Line shopping: best price across books](./tasks/line-shopping) | Python, TypeScript |
| [Line movement and closing lines](./tasks/line-movement-and-closing) | Python |
| [Stream over WebSocket with reconnect](./tasks/websocket-reconnect) | Python, TypeScript; [Go](https://github.com/TheRundown/therundown-go/tree/main/examples/stream-markets) and [Rust](https://github.com/TheRundown/therundown-rust/blob/main/examples/stream_markets.rs) with the SDK |

## Tutorials

| Tutorial | What you build |
| --- | --- |
| [Build an odds screen in Python](./tutorials/odds-screen-python) | A terminal odds board for one sport and date |
| [Build an odds screen in TypeScript (Node.js)](./tutorials/odds-screen-node) | The same board on Node.js |
| [Line shopping across books](./tutorials/line-shopping-25-books) | Every book's price per side for one event, with the best marked |
| [A WebSocket odds reader with reconnect](./tutorials/websocket-reader-reconnect) | Backoff, jitter, and resync from a REST snapshot |
| [An odds API workflow for AI agents with the MCP server](./tutorials/mcp-agent-workflow) | Connect an AI client to the hosted Data MCP |
| [Scan cross-venue dislocations](./tutorials/cross-venue-dislocations) | Compare sharp sportsbook consensus vs. Kalshi/Polymarket (plus zero-datapoint `/api/v2/odds/sample` mode) |

## Run an example

```bash
export RUNDOWN_KEY='<your API key>'
```

Python files run with `python3 <file>`, TypeScript with `npx tsx <file>`, Go with `go run .` and Rust with `cargo run`, each from its own folder. A folder with a `requirements.txt` or a `package.json` needs those packages first.

## What the API returns

V2 event responses nest prices under `events → markets → participants → lines → prices`, with affiliate IDs as keys in `prices`. This abbreviated example illustrates the shape; values are placeholders, not live odds.

```json
{
  "meta": { "delta_last_id": "123456789" },
  "events": [
    {
      "event_id": "…",
      "sport_id": 4,
      "event_date": "…",
      "teams": [{ "name": "Away" }, { "name": "Home" }],
      "markets": [
        {
          "market_id": 1,
          "period_id": 0,
          "participants": [
            {
              "name": "Home",
              "lines": [
                {
                  "prices": { "19": { "price": -110 }, "22": { "price": -105 } }
                }
              ]
            }
          ]
        }
      ]
    }
  ]
}
```

Numeric keys in each line's `prices` map are affiliate (book) IDs. Look them up via `GET /api/v2/affiliates`. A request with neither `main_line=true` nor `hide_closed=true` also returns the closed prices, each with the time it closed in `closed_at`. Dated event snapshots contain the latest recorded prices for that date; they do not reconstruct prices as they stood at a particular time.

## Coverage

Discover IDs with `GET /api/v2/sports`, `GET /api/v2/affiliates`, and `GET /api/v2/markets`. See the [quickstart](https://therundown.io/docs/quickstart) for scoped requests. Availability varies by source, sport, market, and plan.

## Why TheRundown

- **Plans for different needs.** Free includes five-minute-delayed prematch full-game main lines from DraftKings, FanDuel, and BetMGM, at 1 request/second. Starter is $69/month with 60-second-delayed REST; Pro is $249/month with 30-second-delayed REST; Ultra is $599/month with real-time REST and WebSocket access. See [current pricing](https://therundown.io/pricing/api) for details.
- **One schema for everything.** Books and markets use the same structured response format.

## Links

- [Quickstart](https://therundown.io/docs/quickstart)
- [Full API reference](https://docs.therundown.io/)
- [OpenAPI 3 spec](https://docs.therundown.io/openapi.yaml)
- [Pricing](https://therundown.io/pricing/api)
- [Compare to OddsJam](https://therundown.io/compare/oddsjam) · [OpticOdds](https://therundown.io/compare/opticodds) · [DonBest](https://therundown.io/compare/donbest)

## Tests

The tests next to the examples need no key and no network. Run them from their folder:

```bash
python3 -m unittest
```

## License

MIT. See [LICENSE](./LICENSE). Use these snippets in your projects freely.
