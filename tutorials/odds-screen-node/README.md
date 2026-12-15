# Build a terminal odds screen in TypeScript (Node 18)

The same odds screen as the [Python version](../odds-screen-python), written in TypeScript for Node 18 using the built-in `fetch`. It prints today's games for one sport with the moneyline, spread and total from each book, refreshes a fixed number of times, and exits.

**Plan:** works on every plan. Free responses are delayed pre-match data; see [Rate Limits by Plan](https://docs.therundown.io/rate-limits.md) for each tier's delay and burst limit.

Docs: [Quickstart](https://docs.therundown.io/quickstart.md) | [API overview](https://therundown.io/api)

## Run it

There are no runtime dependencies. `tsx` runs the TypeScript file directly, with no build step.

```bash
export RUNDOWN_KEY='<your API key>'
npx tsx odds-screen.ts --sport 4 --refreshes 3 --interval 20
```

Flags: `--sport` (default 4, NBA), `--date` (US Eastern, default today), `--books` (affiliate ids, default `19,22,23`), `--refreshes`, `--interval`, `--limit` (games printed per refresh).

Real output from one run is in [`sample-output.txt`](./sample-output.txt), trimmed.

## How it works

Each refresh is one request:

```
GET https://therundown.io/api/v2/sports/4/events/2026-12-06
    ?offset=300&market_ids=1,2,3,41,42,43&affiliate_ids=19,22,23&main_line=true&hide_closed=true
X-TheRundown-Key: <your API key>
```

- The key is sent in the `X-TheRundown-Key` header, read from `RUNDOWN_KEY`.
- V2 nests prices as `events -> markets -> participants -> lines -> prices`, keyed by affiliate id in `prices`.
- Moneyline and spread participants are matched to teams by `participant.id` against `event.teams[].team_id`. Totals use participant `9` (Over) and `10` (Under).
- A price is shown only when it has no `closed_at`. A price of `0.0001` means off the board and prints as `-`.
- Book names come from one call to `GET /api/v2/affiliates` at startup.

The loop is bounded by `--refreshes`, so the program always exits. For push updates instead of polling, see the [WebSocket reconnect tutorial](../websocket-reader-reconnect) (Ultra and above).

## Next steps

- [Building an Odds Screen](https://docs.therundown.io/guides/building-odds-screen.md)
- [Efficient Polling](https://docs.therundown.io/guides/efficient-polling.md)
