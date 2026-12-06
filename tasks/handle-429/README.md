# Handle HTTP 429

`handle_429.py` wraps a keyed GET with a retry policy built from [Rate Limits by Plan](https://docs.therundown.io/rate-limits):

- A burst-limit `429` ("Rate limit exceeded") carries a short `Retry-After`, usually `1`. The script waits that long (plus up to 0.25 s of jitter) and retries.
- A data-point cap `429` ("Daily data point limit reached" or "Monthly data point limit reached") is a billing window, not a short retry. The script stops at once and reports `Retry-After`, instead of sleeping for hours.
- If `Retry-After` is missing or not a number, it falls back to exponential backoff with jitter, capped by `max_wait`.
- It gives up cleanly after `max_attempts` (default 5) or when `Retry-After` exceeds `max_wait` (default 30 s). Other errors, such as 401, are raised, not retried.

```bash
export RUNDOWN_KEY='<your API key>'
python3 handle_429.py
```

Python standard library only. Works on any plan; burst limits per plan are in [Rate Limits by Plan](https://docs.therundown.io/rate-limits). For ongoing updates, use [delta polling](../poll-with-deltas) where your plan allows it, to reduce request volume.

## How it was tested

A 429 was not provoked on the real API, because keys are shared and limits are per key. `test_handle_429.py` starts a small local `http.server` stub inside the test and scripts its responses, so no network access or key is needed:

```bash
python3 -m unittest -v test_handle_429
```

It covers: `Retry-After` honoured across two 429s then a 200; bounded backoff and a clean give-up with no header; a daily-cap 429 not retried; a `Retry-After` over budget; and a non-429 error not retried. Sleeps are injected, so the suite runs in about a second.

The real run in `handle_429.py` makes one request and, on a 200, prints the event count:

```text
attempt 1: HTTP 200
OK: 6 events
```
