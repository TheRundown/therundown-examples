/**
 * Terminal odds screen: one sport, one date, moneyline / spread / total per book.
 *
 *   export RUNDOWN_KEY='<your API key>'
 *   npx tsx odds-screen.ts --sport 4 --refreshes 3 --interval 20
 *
 * Node 18 built-in fetch, no runtime dependencies. Each refresh makes one events
 * request; the loop is bounded by --refreshes so the script always exits.
 */

const API = 'https://therundown.io/api/v2';
const DEFAULT_BOOKS = '19,22,23'; // DraftKings, BetMGM, FanDuel
const OFFSET = 300; // minutes behind UTC: US Eastern standard time
const MARKET_KIND: Record<number, string> = {
  1: 'ml', 41: 'ml', 2: 'spread', 42: 'spread', 3: 'total', 43: 'total',
};

type Quote = { price?: number | string; closed_at?: string | null };
type Line = { value?: string; prices?: Record<string, Quote> };
type Participant = { id: number; name?: string; lines?: Line[] };
type Market = { market_id: number; participants?: Participant[] };
type Team = { team_id: number; name: string; is_away?: boolean; is_home?: boolean };
type RundownEvent = {
  event_id: string; event_date?: string; teams?: Team[]; markets?: Market[];
  score?: { event_status?: string };
};
type Row = Record<string, string>;

async function get(path: string, key: string, params: Record<string, string> = {}) {
  const url = new URL(API + path);
  for (const [k, v] of Object.entries(params)) url.searchParams.set(k, v);
  const res = await fetch(url, { headers: { 'X-TheRundown-Key': key } });
  if (!res.ok) throw new Error(`HTTP ${res.status} on ${path}`);
  return res.json() as Promise<any>;
}

async function bookNames(key: string): Promise<Record<string, string>> {
  const data = await get('/affiliates', key);
  const names: Record<string, string> = {};
  for (const a of data.affiliates ?? []) names[String(a.affiliate_id)] = a.affiliate_name;
  return names;
}

function fmtPrice(price: unknown): string {
  const p = Number(price);
  if (price == null || price === '' || !Number.isFinite(p) || p === 0.0001) return '-';
  return (p >= 0 ? '+' : '') + p.toFixed(0);
}

function eventRows(event: RundownEvent, books: string[]): Record<string, Row> {
  const teams = event.teams ?? [];
  const awayId = teams.find((t) => t.is_away)?.team_id;
  const homeId = teams.find((t) => t.is_home)?.team_id;
  const rows: Record<string, Row> = {};
  for (const b of books) rows[b] = {};
  // Prematch ids first so an in-play twin, when present, overrides.
  const markets = [...(event.markets ?? [])].sort(
    (a, b) => Number(a.market_id > 3) - Number(b.market_id > 3),
  );
  for (const market of markets) {
    const kind = MARKET_KIND[market.market_id];
    if (!kind) continue;
    for (const part of market.participants ?? []) {
      const side =
        kind === 'total'
          ? ({ 9: 'over', 10: 'under' } as Record<number, string>)[part.id]
          : part.id === awayId ? 'away' : part.id === homeId ? 'home' : undefined;
      if (!side) continue;
      for (const line of part.lines ?? []) {
        for (const book of books) {
          const quote = line.prices?.[book];
          if (!quote || quote.closed_at) continue; // missing or closed
          const text = fmtPrice(quote.price);
          if (kind === 'ml') rows[book][`ml_${side}`] = text;
          else if (kind === 'spread') rows[book][`spread_${side}`] = `${line.value ?? '?'} ${text}`;
          else rows[book][side] = `${side === 'over' ? 'o' : 'u'}${line.value ?? '?'} ${text}`;
        }
      }
    }
  }
  return rows;
}

const COLS: [string, string | null][] = [
  ['Book', null], ['ML away', 'ml_away'], ['ML home', 'ml_home'],
  ['Spread away', 'spread_away'], ['Spread home', 'spread_home'],
  ['Over', 'over'], ['Under', 'under'],
];

function render(events: RundownEvent[], books: string[], names: Record<string, string>, limit: number) {
  const out: string[] = [];
  let shown = 0;
  for (const event of events) {
    if (shown >= limit) break;
    const teams = event.teams ?? [];
    const away = teams.find((t) => t.is_away)?.name ?? '?';
    const home = teams.find((t) => t.is_home)?.name ?? '?';
    const rows = eventRows(event, books);
    if (!Object.values(rows).some((r) => Object.keys(r).length)) continue;
    shown++;
    out.push(`${away} @ ${home}  [${event.event_date ?? ''}  ${event.score?.event_status ?? ''}]`);
    const table: string[][] = [COLS.map(([h]) => h)];
    for (const book of books) {
      if (!Object.keys(rows[book]).length) continue;
      table.push([names[book] ?? book, ...COLS.slice(1).map(([, k]) => rows[book][k as string] ?? '-')]);
    }
    const widths = COLS.map((_, i) => Math.max(...table.map((r) => r[i].length)));
    for (const r of table) out.push('  ' + r.map((c, i) => c.padEnd(widths[i])).join('  '));
    out.push('');
  }
  return out.length ? out.join('\n') : 'No events with open prices for this scope.';
}

function arg(name: string, fallback: string): string {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

async function main() {
  const key = process.env.RUNDOWN_KEY;
  if (!key) {
    console.error('Set RUNDOWN_KEY first; see https://docs.therundown.io/quickstart');
    process.exit(1);
  }
  const sport = arg('sport', '4');
  const date = arg('date', new Date(Date.now() - OFFSET * 60_000).toISOString().slice(0, 10));
  const books = arg('books', DEFAULT_BOOKS).split(',').map((b) => b.trim()).filter(Boolean);
  const refreshes = Number(arg('refreshes', '3'));
  const interval = Number(arg('interval', '20'));
  const limit = Number(arg('limit', '3'));
  const names = await bookNames(key);

  for (let n = 1; n <= refreshes; n++) {
    const data = await get(`/sports/${sport}/events/${date}`, key, {
      offset: String(OFFSET),
      market_ids: '1,2,3,41,42,43',
      affiliate_ids: books.join(','),
      main_line: 'true',
      hide_closed: 'true',
    });
    const stamp = new Date().toISOString().slice(11, 19);
    console.log(`--- refresh ${n}/${refreshes} at ${stamp} UTC  sport ${sport}  ${date} ---`);
    console.log(render(data.events ?? [], books, names, limit));
    if (n < refreshes) await new Promise((r) => setTimeout(r, interval * 1000));
  }
}

main().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
