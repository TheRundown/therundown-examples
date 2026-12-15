// Make one keyed request and print the usage and entitlement headers.
// Run: RUNDOWN_KEY=<your key> npx --yes tsx response-headers.ts   (Node 18+, built-in fetch)
// A header the server did not send prints as "(not sent)". Missing is not zero:
// for example, a missing X-Data-Delay-Seconds means the delay is unknown.

// Headers named in https://docs.therundown.io/rate-limits (Usage Headers).
const HEADERS = [
  'X-Datapoints', 'X-Datapoints-Used', 'X-Datapoints-Remaining', 'X-Datapoints-Limit',
  'X-Datapoints-Period', 'X-Datapoints-Reset', 'X-Tier', 'X-Rate-Limit',
  'X-Data-Delay-Seconds', 'X-Bookmakers', 'X-Periods', 'X-History-Access',
  'X-Live-Odds-Access', 'X-Websocket-Access',
];

async function main() {
  const key = process.env.RUNDOWN_KEY;
  if (!key) {
    console.error('Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart');
    process.exit(1);
  }
  const OFFSET = 300; // minutes behind UTC: US Eastern standard time
  const today = new Date(Date.now() - OFFSET * 60_000).toISOString().slice(0, 10);
  const url =
    `https://therundown.io/api/v2/sports/4/events/${today}?offset=${OFFSET}` +
    '&affiliate_ids=19,22,23&market_ids=1&main_line=true&hide_closed=true';
  const response = await fetch(url, { headers: { 'X-TheRundown-Key': key } });
  console.log(`HTTP ${response.status}`);
  for (const name of HEADERS) {
    console.log(`${(name + ':').padEnd(26)} ${response.headers.get(name) ?? '(not sent)'}`);
  }
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
