# Line movement and closing line

For one finished event, print each book's opening moneyline next to its closing moneyline, then a short price history for one side.

```bash
export RUNDOWN_KEY='<your API key>'
python3 line_movement.py            # first finished NBA game from yesterday (UTC)
python3 line_movement.py EVENT_ID   # or a specific event
```

Python standard library only.

## Endpoints

| Call | Returns |
| --- | --- |
| `GET /api/v2/events/{eventID}/openers` | Earliest recorded price for each line and book. |
| `GET /api/v2/events/{eventID}/closing` | Latest recorded price at or before the scheduled start. Provisional before the start. |
| `GET /api/v2/events/{eventID}/markets/{marketID}/history` | Chart series grouped by book (`t` time, `p` price, `l` line, oldest first). `participant_id` isolates one side. |

All three take `market_ids` and `affiliate_ids`; the script uses `market_ids=1` and books 19, 22, 23. See [Historical Odds & Line Movement](https://docs.therundown.io/guides/historical-odds).

## Plan

Per that guide: price history needs Starter or above (7 days of odds history on Starter, 30 on Pro, longer above), and opening and closing lines are included on Pro and above. Dated requests also apply your plan's history window. Check your plan in [Rate Limits by Plan](https://docs.therundown.io/rate-limits). A request outside your plan's history window returns 403.

## Sample output

Trimmed real output from one run:

```text
GET /events/1a8bcd066bbf23306db3403ae621f279/openers  HTTP 200  X-Data-Delay-Seconds: (not sent)

Event 1a8bcd066bbf23306db3403ae621f279: moneyline opener -> closer
  Philadelphia 76ers     DraftKings  -158 -> -115
  Atlanta Hawks          DraftKings  +133 -> -103

First 8 recorded points, oldest first (participant 4, DraftKings)
  2026-11-28T05:23:03Z  -158  Philadelphia 76ers
  2026-11-28T05:37:59Z  -155  Philadelphia 76ers
  2026-11-28T06:11:40Z  -118  Philadelphia 76ers
```

History `price` values arrive as strings such as `"-158.0000"`; the script converts them to numbers.
