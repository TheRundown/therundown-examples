// For one event, find the best price per side across the books in the response.
// Run: RUNDOWN_KEY=<your key> npx --yes tsx line-shopping.ts [event_id]   (Node 18+, built-in fetch)
// Without an event_id it picks the first event today that has open moneyline prices.
// American odds: a higher number is a better price for the bettor (+350 beats +341, -438 beats -450).

const BASE = 'https://therundown.io/api/v2';
const BOOKS: Record<string, string> = { '19': 'DraftKings', '22': 'BetMGM', '23': 'FanDuel' };
const OFFSET = 300; // minutes behind UTC: US Eastern standard time
const PARAMS = 'market_ids=1&affiliate_ids=19,22,23&main_line=true&hide_closed=true';

// V2 marks a closed price with a non-empty closed_at (V1 used a 0.0001 sentinel; skipped too).
function openPrice(quote: any): number | null {
  if (quote.closed_at) return null;
  if (quote.price == null || typeof quote.price === 'boolean') return null;
  const price = Number(quote.price);
  return Number.isFinite(price) && price !== 0 && price !== 0.0001 ? price : null;
}

const signed = (n: number) => (n > 0 ? `+${n}` : `${n}`);

async function main() {
  const key = process.env.RUNDOWN_KEY;
  if (!key) {
    console.error('Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart');
    process.exit(1);
  }
  const eventId = process.argv[2];
  const today = new Date(Date.now() - OFFSET * 60_000).toISOString().slice(0, 10);
  const path = eventId ? `/events/${eventId}?` : `/sports/4/events/${today}?offset=${OFFSET}&`;
  const response = await fetch(`${BASE}${path}${PARAMS}`, { headers: { 'X-TheRundown-Key': key } });
  console.log(
    `HTTP ${response.status}  X-Data-Delay-Seconds: ${response.headers.get('X-Data-Delay-Seconds') ?? '(not sent)'}`,
  );
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const body: any = await response.json();

  for (const event of body.events ?? []) {
    const lines: string[] = [];
    for (const market of event.markets ?? []) {
      for (const participant of market.participants ?? []) {
        for (const line of participant.lines ?? []) {
          const quotes: Record<string, number> = {};
          for (const [book, quote] of Object.entries<any>(line.prices ?? {})) {
            const price = openPrice(quote);
            if (price !== null) quotes[book] = price;
          }
          const prices = Object.values(quotes);
          if (!prices.length) continue;
          const top = Math.max(...prices);
          const at = Object.keys(quotes).filter((b) => quotes[b] === top).map((b) => BOOKS[b] ?? b);
          const others = Object.entries(quotes).map(([b, p]) => `${BOOKS[b] ?? b} ${signed(p)}`).join(', ');
          lines.push(`  market ${market.market_id}  ${participant.name.padEnd(20)} best ${signed(top)} at ${at.join(' / ')}   [${others}]`);
        }
      }
    }
    if (!lines.length) continue;
    const [away, home] = event.teams.map((t: any) => t.name);
    console.log(`${away} @ ${home}  (${event.event_id})`);
    console.log(lines.join('\n'));
    return;
  }
  console.log('No event with open prices found; try another sport or date.');
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
