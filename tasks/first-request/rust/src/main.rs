// The smallest keyed V2 request: today's NBA moneylines from three books.
// Run: RUNDOWN_KEY=<your key> cargo run --release -q
use serde_json::Value;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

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
    let today = today();
    let url = format!(
        "https://therundown.io/api/v2/sports/4/events/{today}?offset={OFFSET}&affiliate_ids=19,22,23&market_ids=1&main_line=true&hide_closed=true"
    );
    let client = reqwest::blocking::Client::builder().timeout(Duration::from_secs(15)).build()?;
    let resp = client.get(url).header("X-TheRundown-Key", key).send()?;
    let status = resp.status();
    let used = resp.headers().get("X-Datapoints").and_then(|v| v.to_str().ok()).unwrap_or("(not sent)").to_string();
    let delay = resp.headers().get("X-Data-Delay-Seconds").and_then(|v| v.to_str().ok()).unwrap_or("(not sent)").to_string();
    println!("HTTP {}  X-Datapoints: {}  X-Data-Delay-Seconds: {}", status.as_u16(), used, delay);
    if !status.is_success() {
        std::process::exit(1);
    }
    let body: Value = resp.json()?;
    if body["events"].as_array().map_or(true, |events| events.is_empty()) {
        println!("No NBA games on {today}. Try another date or sport ID.");
    }
    for event in body["events"].as_array().into_iter().flatten().take(3) {
        println!("\n{} @ {}  ({})", event["teams"][0]["name"].as_str().unwrap_or("?"),
            event["teams"][1]["name"].as_str().unwrap_or("?"), event["event_date"].as_str().unwrap_or("?"));
        for market in event["markets"].as_array().into_iter().flatten() {
            for participant in market["participants"].as_array().into_iter().flatten() {
                for line in participant["lines"].as_array().into_iter().flatten() {
                    for (book, quote) in line["prices"].as_object().into_iter().flatten() {
                        if quote["closed_at"].as_str().map_or(false, |s| !s.is_empty()) {
                            continue; // V2 marks a closed price with closed_at
                        }
                        println!("  {:<24} book {}  {:+}", participant["name"].as_str().unwrap_or("?"), book,
                            quote["price"].as_f64().unwrap_or(0.0));
                    }
                }
            }
        }
    }
    Ok(())
}
