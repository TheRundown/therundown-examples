#!/usr/bin/env bash
# The smallest keyed V2 request: today's NBA moneylines from three books.
# Run: RUNDOWN_KEY=<your key> bash first-request.sh   (needs curl and jq)
set -euo pipefail
: "${RUNDOWN_KEY:?Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart}"

# EST5 is 300 minutes behind UTC, the same as offset=300 below.
TODAY=$(TZ=EST5 date +%F)
# The key goes in a curl config on stdin so it never shows in the process list.
curl -fsS -D >(grep -iE '^(HTTP|x-datapoints:|x-data-delay-seconds:)' >&2) --connect-timeout 10 --max-time 30 --config - <<CFG | jq -r --arg today "$TODAY" '
  if (.events | length) == 0 then "No NBA games on \($today). Try another date or sport ID." else
  .events[:3][] | "\(.teams[0].name) @ \(.teams[1].name)",
  (.markets[]?.participants[] | .name as $n | .lines[].prices | to_entries[]
    | select((.value.closed_at // "") == "")
    | "  \($n)  book \(.key)  \(.value.price)")
  end'
url = "https://therundown.io/api/v2/sports/4/events/${TODAY}?offset=300&affiliate_ids=19,22,23&market_ids=1&main_line=true&hide_closed=true"
header = "X-TheRundown-Key: ${RUNDOWN_KEY}"
CFG
