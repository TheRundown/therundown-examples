// The smallest keyed V2 request: today's NBA moneylines from three books.
// Run: RUNDOWN_KEY=<your key> npx --yes tsx first-request.ts   (Node 18+, built-in fetch)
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
  console.log(
    `HTTP ${response.status}  X-Datapoints: ${response.headers.get('X-Datapoints')}` +
      `  X-Data-Delay-Seconds: ${response.headers.get('X-Data-Delay-Seconds') ?? '(not sent)'}`,
  );
  if (!response.ok) process.exit(1);

  const body: any = await response.json();
  const events = body.events ?? [];
  if (events.length === 0) console.log(`No NBA games on ${today}. Try another date or sport ID.`);
  for (const event of events.slice(0, 3)) {
    const [away, home] = event.teams.map((t: any) => t.name);
    console.log(`\n${away} @ ${home}  (${event.event_date})`);
    for (const market of event.markets ?? []) {
      for (const participant of market.participants) {
        for (const line of participant.lines) {
          for (const [book, quote] of Object.entries<any>(line.prices)) {
            if (quote.closed_at) continue; // V2 marks a closed price with closed_at
            const price = quote.price > 0 ? `+${quote.price}` : `${quote.price}`;
            console.log(`  ${participant.name.padEnd(24)} book ${book}  ${price}`);
          }
        }
      }
    }
  }
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
