# Line shopping across books

Pick one game, pull every book's price in one request, and see which book pays the most on each side.

**Plans and book count.** Which books your key can read depends on your plan. The docs do not tie a specific number of books to a specific plan, so this tutorial does not either. Your key's `X-Bookmakers` response header lists the book ids it can access, or `all` (see [Rate Limits by Plan](https://docs.therundown.io/rate-limits.md)), and the script prints how many books quoted the game. The published roster is on [Sportsbook / Affiliate IDs](https://docs.therundown.io/reference/sportsbooks.md) and the docs page titled "Coverage: 25+ Books" is [Sports](https://docs.therundown.io/reference/sports.md). In the run saved in `sample-output.txt`, 26 books quoted the game. The Free plan serves delayed pre-match data and the example in this repo's root README requests three books on it. Add `affiliate_ids` to the request to narrow the books (see Cost below).

Docs: [Quickstart](https://docs.therundown.io/quickstart.md) | [API overview](https://therundown.io/api)

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export RUNDOWN_KEY='<your API key>'
python best_prices.py                       # first open NBA game today (UTC)
python best_prices.py --event-id <event_id> # or choose a game
python best_prices.py --top 0               # list every book instead of the top 5
```

Real output from one run is in [`sample-output.txt`](./sample-output.txt), trimmed to the first 40 lines.

## The V2 price shape

A V2 event response nests prices like this:

```
events -> markets -> participants -> lines -> prices
```

- an **event** is one game;
- a **market** is a bet type (`1` moneyline, `2` spread, `3` total);
- a **participant** is a side (a team, or Over and Under for totals);
- a **line** is one line value for that participant (for example `-9.5`; moneylines have no value);
- **`prices`** is an object keyed by affiliate id. Each value holds that book's `price`, `updated_at` and other fields.

So the same line at 26 books is one `lines[]` entry with 26 keys under `prices`. See the [data model](https://docs.therundown.io/reference/data-model.md).

```json
{
  "participants": [{
    "name": "Houston Rockets",
    "lines": [{ "prices": { "19": { "price": -438 }, "23": { "price": -450 } } }]
  }]
}
```

(abbreviated from the run in `sample-output.txt`: Houston at DraftKings and FanDuel)

## Book names

Affiliate ids are numbers. The script maps them to names with `GET https://therundown.io/api/v2/affiliates` (`/api/v2/sportsbooks` is an alias), which returns `affiliate_id` and `affiliate_name` for each published book.

## Closed prices

A price a book has pulled is closed. In V2, closed prices carry a non-empty `closed_at`; the script skips them, and the request also passes `hide_closed=true`. In V1 the same state was shown as the `0.0001` off-board value. The script additionally refuses to rank a price of `0.0001`, as the [Sentinel Values](https://docs.therundown.io/reference/sentinel-values.md) page advises.

## Finding the best price

Prices are American odds, so a larger number is a better payout: `+376` beats `+370`, and `-104` beats `-109`. The script groups prices by market, side and line value, sorts them, and marks the highest with `<- best`. Ties are all marked. Books are compared only when they quote the same line value, so `+9.5` and `+10` are separate groups.

Some books in the list are prediction markets or exchanges (Kalshi, Polymarket, Novig and others). Their prices are real quotes but work differently from a sportsbook, so check each book's terms before treating them as interchangeable.

## Cost

The request has no `affiliate_ids` filter, so it returns every book the key can see for moneyline, spread and total main lines. One game across 26 books cost 158 data points in our run (see the `X-Datapoints` header). Add `affiliate_ids=19,23` to narrow it. Details: [Rate Limits by Plan](https://docs.therundown.io/rate-limits.md).
