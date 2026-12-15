# Build a terminal odds screen in Python

A small program that prints today's games for one sport with the moneyline, spread and total from each book side by side, then refreshes a fixed number of times and exits.

**Plan:** works on every plan. Free responses are delayed pre-match data; see [Rate Limits by Plan](https://docs.therundown.io/rate-limits.md) for the delay and burst limit of each tier. The default books (DraftKings, BetMGM, FanDuel) and the one-request-per-refresh pattern stay within Free's 1 request per second.

Docs: [Quickstart](https://docs.therundown.io/quickstart.md) | [API overview](https://therundown.io/api)

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export RUNDOWN_KEY='<your API key>'
python odds_screen.py --sport 4 --refreshes 3 --interval 20
```

Flags: `--sport` (default 4, NBA), `--date` (US Eastern, default today), `--books` (affiliate ids, default `19,22,23`), `--refreshes`, `--interval`, `--limit` (games printed per refresh).

Real output from one run is in [`sample-output.txt`](./sample-output.txt), trimmed.

## How it works

**1. One request per refresh.** The script calls the V2 events endpoint for one sport and one date. `offset=300` starts the day at midnight US Eastern standard time, not midnight UTC:

```
GET https://therundown.io/api/v2/sports/4/events/2026-12-06
    ?offset=300
    &market_ids=1,2,3,41,42,43
    &affiliate_ids=19,22,23
    &main_line=true
    &hide_closed=true
X-TheRundown-Key: <your API key>
```

The key travels in the `X-TheRundown-Key` header and is read from `RUNDOWN_KEY`. Market 1, 2 and 3 are the full-game moneyline, spread and total; 41, 42 and 43 are their in-play twins. `main_line=true` keeps the payload small, and `hide_closed=true` drops prices a book has closed. Filters matter for cost: each returned event costs 2 data points plus 1 per price, so narrow requests are cheap (see [Rate Limits](https://docs.therundown.io/rate-limits.md)).

**2. Book names.** Once at startup it calls `GET /api/v2/affiliates` to map affiliate ids (such as `19`) to names.

**3. Reading the response.** V2 nests prices as `events -> markets -> participants -> lines -> prices`, and `prices` is keyed by affiliate id. The script:

- finds the away and home team ids in `event.teams` and matches them to moneyline and spread participants by `participant.id`;
- reads totals from the two result participants (`9` is Over, `10` is Under);
- shows a price only when that book's price has no `closed_at`;
- treats a price of `0.0001` as off the board and prints `-`.

Spread and total cells include the line each book quotes, because books can have different main lines (see the Milwaukee game in the sample).

**4. Bounded refresh.** The loop runs `--refreshes` times with `--interval` seconds between them, then exits. Free's cap is 1 request per second, so keep the interval well above that. For updates faster than polling, see the [WebSocket tutorial](../websocket-reader-reconnect) (Ultra and above).

## Next steps

- [Building an Odds Screen](https://docs.therundown.io/guides/building-odds-screen.md) in the docs.
- [Efficient Polling](https://docs.therundown.io/guides/efficient-polling.md) for deltas instead of full snapshots.
- The same program in TypeScript: [`../odds-screen-node`](../odds-screen-node).
