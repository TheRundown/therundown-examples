# Line shopping

For one event, find the best price on each side across the books in the response.

| File | Run |
| --- | --- |
| `line_shopping.py` | `python3 line_shopping.py [event_id]` |
| `line-shopping.ts` | `npx --yes tsx line-shopping.ts [event_id]` (Node 18+) |

```bash
export RUNDOWN_KEY='<your API key>'
python3 line_shopping.py
```

With no `event_id` it picks the first event today with open moneyline prices. It requests full-game moneylines (`market_ids=1`) for DraftKings, BetMGM and FanDuel (`affiliate_ids=19,22,23`).

## How it reads the response

V2 prices nest under `events -> markets -> participants -> lines -> prices`, with affiliate IDs as the keys of `prices`. For each participant and line value, the script compares the open prices and keeps the highest American-odds number (+350 beats +341, and -438 beats -450). Books tied at the best price are all listed.

## Closed prices

V2 marks a closed price with a non-empty `closed_at`; the examples skip those. V1 used a `0.0001` sentinel to mean off the board. These examples use V2, and also skip a `0.0001` or `0` price defensively.

## Plan

Uses the three books above. Which books and what delay your plan includes: [Rate Limits by Plan](https://docs.therundown.io/rate-limits).

## Sample output

Trimmed real output from one run (Python):

```text
HTTP 200  X-Data-Delay-Seconds: (not sent)
Phoenix @ Houston  (89ed9a8c8b9208d29c0174425597583b)
  market 1  Phoenix Suns         best +350 at BetMGM / FanDuel   [DraftKings +341, BetMGM +350, FanDuel +350]
  market 1  Houston Rockets      best -438 at DraftKings   [DraftKings -438, BetMGM -450, FanDuel -450]
```
