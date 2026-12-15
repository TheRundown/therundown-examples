// Make one keyed request and print the usage and entitlement headers.
// Run: RUNDOWN_KEY=<your key> cargo run --release -q
// A header the server did not send prints as "(not sent)". Missing is not zero.
use std::time::{Duration, SystemTime, UNIX_EPOCH};

// Headers named in https://docs.therundown.io/rate-limits (Usage Headers).
const HEADERS: [&str; 14] = [
    "X-Datapoints", "X-Datapoints-Used", "X-Datapoints-Remaining", "X-Datapoints-Limit",
    "X-Datapoints-Period", "X-Datapoints-Reset", "X-Tier", "X-Rate-Limit",
    "X-Data-Delay-Seconds", "X-Bookmakers", "X-Periods", "X-History-Access",
    "X-Live-Odds-Access", "X-Websocket-Access",
];

const OFFSET: i64 = 300; // minutes behind UTC: US Eastern standard time

// Today's date at that offset (civil-from-days), no date crate needed.
fn today() -> String {
    let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs() as i64;
    let z = (now - OFFSET * 60) / 86400 + 719468;
    let era = z.div_euclid(146097);
    let doe = z.rem_euclid(146097);
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let y = yoe + era * 400 + if m <= 2 { 1 } else { 0 };
    format!("{y:04}-{m:02}-{d:02}")
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let key = std::env::var("RUNDOWN_KEY")
        .map_err(|_| "Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart")?;
    let url = format!(
        "https://therundown.io/api/v2/sports/4/events/{}?offset={OFFSET}&affiliate_ids=19,22,23&market_ids=1&main_line=true&hide_closed=true",
        today()
    );
    let client = reqwest::blocking::Client::builder().timeout(Duration::from_secs(15)).build()?;
    let resp = client.get(url).header("X-TheRundown-Key", key).send()?;
    println!("HTTP {}", resp.status().as_u16());
    for name in HEADERS {
        let value = resp.headers().get(name).and_then(|v| v.to_str().ok()).unwrap_or("(not sent)");
        println!("{:<26} {}", format!("{name}:"), value);
    }
    Ok(())
}
