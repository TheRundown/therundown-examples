# Poll with deltas

Takes one events snapshot, then polls `GET /api/v2/markets/delta` for price changes, bounded to a few iterations. It follows [Efficient Polling](https://docs.therundown.io/guides/efficient-polling).

```bash
export RUNDOWN_KEY='<your API key>'
python3 poll_deltas.py --iterations 3
```

## Which cursor goes where

- `/api/v2/markets/delta` (price changes) uses an **integer** cursor. Seed it from the events snapshot's `meta.delta_last_id`, then follow the `meta.delta_last_id` in each delta response. The script also passes the snapshot's `affiliate_visibility_token` as the [OpenAPI spec](https://docs.therundown.io/openapi.yaml) describes, and re-bootstraps once from a fresh snapshot if the API answers 400/409 or `reset_required`.
- `/api/v2/delta` (line and score changes) uses a different **ordered UUID** cursor that only its own responses return. Passing the integer snapshot cursor to it returns a 400. This example does not use it.
- Never seed with `last_id=0`; the script stops if no valid positive cursor exists.

## Read until `has_more` is `false`

One request returns at most 5,000 changes and looks through a limited part of the feed. So a response can be full, or empty, while more is waiting. In each poll, the script sends the next request right away until `meta.has_more` is `false`. After `MAX_PAGES` requests, it continues in the next poll from the cursor it has.

## The delay condition

Delta polling is for keys with **known zero data delay**. The docs say delayed plans use narrow, repeated event snapshots instead, and that a missing `X-Data-Delay-Seconds` header means the delay is unknown, not zero. So the script uses deltas only when both hold:

1. you set `RUNDOWN_ZERO_DELAY_ENTITLEMENT=1` (your declaration that your plan has zero delay), and
2. the snapshot response explicitly reports `X-Data-Delay-Seconds: 0`.

Otherwise it repeats the same narrow snapshot (`--interval` seconds apart, default 30) and prints how many prices changed. Real-time plans are listed in [Rate Limits by Plan](https://docs.therundown.io/rate-limits); on Free (5-minute delay, 1 request per second) the snapshot mode is the one to use.

Delta rows are scoped by sport, not date, so rows for events missing from the snapshot are ignored. A row with a non-empty `closed_at` closes the line. After that, only a row with `change_type: "reopen"` opens it again. The script skips other rows for a closed line, because a price change from just before the close can arrive after it.

## Testing and sample output

`test_poll_deltas.py` runs the delta path against a local stub server (cursor handling, merge rules, and the gating above); no real API is used:

```bash
python3 -m unittest -v test_poll_deltas
```

The real run below used a key with no `X-Data-Delay-Seconds` header, so it took the snapshot path (trimmed real output):

```text
snapshot: HTTP 200, 6 events, 24 open prices, X-Data-Delay-Seconds=(not sent)
mode: repeated narrow snapshots (delta needs known zero delay; see README)
poll 1: snapshot, 0 prices changed, open prices=24
```

The delta branch was also run against the live API on a busy NBA evening, from a cursor about 5,000,000 changes back. The first poll needed six requests, and each poll after that needed one.
