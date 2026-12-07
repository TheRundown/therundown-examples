# Scan cross-venue dislocations (sportsbooks vs. prediction exchanges)

Compare de-vigged sharp sportsbook consensus against Kalshi, Polymarket, Novig, ProphetX, and retail sportsbooks in a single API call.

- **Zero-datapoint preview (any key, including Free):** pass `--sample` to call `GET /api/v2/odds/sample` (`X-Datapoints: 0`). It returns a complete fixed NBA event payload including sample fair-value consensus and cross-venue dislocation rows.
- **Live ranked dislocations (Ultra+):** run without `--sample` to call `GET /api/v2/sports/{sport_id}/odds/dislocations/{date}`.

Docs: [Get Cross-Venue Dislocations](https://docs.therundown.io/api-reference/generated/v2-odds/get-cross-venue-dislocations) | [Get Odds Sample](https://docs.therundown.io/api-reference/generated/v2-odds/get-odds-sample)

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export RUNDOWN_KEY='<your API key>'

# Zero-datapoint showcase (works on Free+ keys):
python dislocations_scanner.py --sample

# Live NBA exchange dislocations >= 150 bps (Ultra+):
python dislocations_scanner.py --sport 4 --venue exchange --min-edge-bps 150 --sort ev
```

## Key response fields

Each row in `dislocations[]` includes:
- `affiliate_name` and `venue_type` (`exchange` or `sportsbook`)
- `posted_price`, `posted_decimal`, and `posted_implied_probability`
- `fair_probability`, `fair_decimal`, and `fair_price` (de-vigged sportsbook consensus core)
- `dislocation_bps` (positive probability edge in basis points), `ev_pct`, and `kelly_fraction`
- `liquidity_usd`, `executable_stake_usd`, and `estimated_executable_profit_usd` (when top-of-book exchange depth is reported)
