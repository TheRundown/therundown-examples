/**
 * Bounded WebSocket reader with reconnect: exponential backoff plus jitter.
 *
 * Ultra plan or above (WebSocket access). One concurrent connection on Ultra,
 * shared by every WebSocket route on the account, so run one reader at a time.
 *
 *   npm install
 *   export RUNDOWN_KEY='<your API key>'
 *   npx tsx ws-reconnect.ts --seconds 18 --max-messages 40
 *   npx tsx ws-reconnect.ts --seconds 18 --drop-after-seconds 6   # exercise the reconnect path once
 *
 * Stops after --seconds, or after --max-messages price frames, whichever is first.
 */
import WebSocket from 'ws';

const BASE = 'wss://therundown.io/api/v2/ws/markets';
const REST = 'https://therundown.io/api/v2';
const BACKOFF_START = 1;
const BACKOFF_CAP = 30;
const IDLE_LIMIT_MS = 30_000; // docs: no frame (heartbeats included) for 30s+ means dead

function arg(name: string, fallback: string): string {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

const key = process.env.RUNDOWN_KEY;
if (!key) {
  console.error('Set RUNDOWN_KEY first; see https://docs.therundown.io/guides/websocket-streaming');
  process.exit(1);
}
const seconds = Number(arg('seconds', '20'));
const maxMessages = Number(arg('max-messages', '50'));
const sport = arg('sport', '4');
const books = arg('books', '19,22,23');
const dropAfter = Number(arg('drop-after-seconds', '0'));
const query = `sport_ids=${sport}&market_ids=1,2,3&affiliate_ids=${books}&main_line=true`;
const url = process.argv.includes('--url') ? arg('url', '') : `${BASE}?${query}`;

/** Never let the key reach the terminal, even inside a library error string. */
const redact = (text: unknown) => String(text).split(key).join('***');
const say = (msg: string) => console.log(`${new Date().toISOString().slice(11, 19)}  ${msg}`);
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

class Stop extends Error {}

const state = {
  attempt: 0, messages: 0, done: false, dropped: false,
  deadline: Date.now() + seconds * 1000,
};

async function fetchSnapshot(): Promise<[number, string]> {
  const OFFSET = 300; // minutes behind UTC: US Eastern standard time
  const date = new Date(Date.now() - OFFSET * 60_000).toISOString().slice(0, 10);
  const res = await fetch(
    `${REST}/sports/${sport}/events/${date}?offset=${OFFSET}&market_ids=1&affiliate_ids=${books}&main_line=true&hide_closed=true`,
    { headers: { 'X-TheRundown-Key': key! } },
  );
  if (!res.ok) throw new Error(`snapshot HTTP ${res.status}`);
  const body: any = await res.json();
  return [(body.events ?? []).length, res.headers.get('x-datapoints') ?? '?'];
}

type Outcome = { code?: number; reason?: string; retryAfter?: string; status?: number; error?: string };

async function resyncNow() {
  try {
    const [n, cost] = await fetchSnapshot();
    say(`resync: REST snapshot returned ${n} events (X-Datapoints ${cost})`);
  } catch (err) {
    say(`resync failed: ${redact((err as Error).message)}`);
  }
}

/** One connection. Resolves with how it ended; never rejects. */
function runOnce(resync: boolean): Promise<Outcome> {
  return new Promise((resolve) => {
    const ws = new WebSocket(url, {
      headers: { 'X-TheRundown-Key': key! },
      handshakeTimeout: 10_000,
      perMessageDeflate: false, // Node.js unpacks compressed messages slowly: a large stream can fall behind
    });
    let opened = 0;
    let lastFrame = Date.now();
    let result: Outcome | null = null;
    const timer = setInterval(() => {
      if (Date.now() >= state.deadline || state.messages >= maxMessages) {
        state.done = true;
        ws.close(1000, 'done');
      } else if (dropAfter && !state.dropped && opened && Date.now() - opened >= dropAfter * 1000) {
        state.dropped = true;
        say('forced close for the demo (client side, not a network failure)');
        result = { code: 4000, reason: 'demo' };
        ws.close(4000, 'demo');
      } else if (opened && Date.now() - lastFrame > IDLE_LIMIT_MS) {
        say('no frame for 30s, treating the connection as dead');
        ws.terminate();
      }
    }, 250);
    ws.on('open', () => {
      opened = Date.now();
      say(`connected (attempt ${state.attempt + 1})`);
      if (resync) void resyncNow(); // after connecting, so that no change falls in between
    });
    ws.on('message', (raw) => {
      lastFrame = Date.now();
      state.attempt = 0; // a live connection that delivers frames resets the backoff
      const msg = JSON.parse(raw.toString());
      if (msg.meta?.type === 'heartbeat') say('heartbeat');
      else if (msg.meta?.type === 'market_price') {
        state.messages++;
        const d = msg.data;
        const price = d.closed_at ? 'closed' : d.price; // a closed line keeps its last price
        say(
          `[${state.messages}] event=${String(d.event_id ?? '?').slice(0, 8)} book=${d.affiliate_id} ` +
            `market=${d.market_id} line=${d.line} price=${price} (was ${d.previous_price})`,
        );
      }
    });
    ws.on('unexpected-response', (_req, res) => {
      result = { status: res.statusCode, retryAfter: res.headers['retry-after'] as string | undefined };
      res.resume();
    });
    ws.on('error', (err) => {
      result = { ...result, error: `${(err as Error).name}: ${redact((err as Error).message)}` };
    });
    ws.on('close', (code, reason) => {
      clearInterval(timer);
      resolve({ ...(result ?? {}), code: result?.code ?? code, reason: result?.reason ?? reason.toString() });
    });
  });
}

function planDelay(o: Outcome): number {
  if (o.reason?.includes('do_not_reconnect')) throw new Stop(`server said do not reconnect (${o.reason})`);
  if (o.retryAfter) return Number(o.retryAfter) + Math.random();
  if (o.reason === 'max_lifetime:reconnect_normally' || o.reason === 'server_draining:reconnect_and_catchup')
    return Math.random(); // documented as reconnect immediately
  const base = Math.min(BACKOFF_START * 2 ** state.attempt, BACKOFF_CAP);
  return Math.min(base + Math.random(), BACKOFF_CAP);
}

async function main(): Promise<number> {
  say(`endpoint ${redact(url.split('?')[0])}  filters ${query}`);
  let first = true;
  while (!state.done && Date.now() < state.deadline) {
    const outcome = await runOnce(!first);
    first = false;
    if (state.done) break;
    if (outcome.status) {
      say(`upgrade rejected: HTTP ${outcome.status}`);
      if (outcome.status === 401 || outcome.status === 403) {
        say('auth or plan problem; reconnecting will not help, stopping');
        return 2;
      }
    } else if (outcome.error) say(`connection error: ${outcome.error}`);
    else say(`closed: code=${outcome.code} reason=${outcome.reason}`);
    let delay: number;
    try {
      delay = planDelay(outcome);
    } catch (e) {
      say((e as Error).message);
      return 3;
    }
    const remaining = state.deadline - Date.now();
    if (remaining <= 0) break;
    delay = Math.min(delay, remaining / 1000);
    say(`reconnecting in ${delay.toFixed(1)}s (backoff step ${state.attempt})`);
    state.attempt++;
    await sleep(delay * 1000);
  }
  say(`done: ${state.messages} price frames`);
  return 0;
}

main().then((code) => process.exit(code));
